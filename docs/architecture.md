# PST-SLVD architecture

## 1. Algorithm (as implemented, bit-true in `model/slvd_golden.py`)

1. **Trellis.** The encoder register has bit 6 = u_t and bits 5..0 = u_{t-1}..u_{t-6}, with state s = bits 5..0. A radix-4 stage j consumes u_{2j-2} and u_{2j-1}. Predecessor x (0..3) of state s is `{s[3:0], x}`. The input bits are recovered from the state as u_{2j-2} = S_j[4] and u_{2j-1} = S_j[5].
2. **Forward pass.** IW wrap-around iterations. The path metrics at the end of an iteration initialize the next one (WAVA-style [3]). Every node chooses the minimum of 4 radix-4 candidates, with ties going to the lowest index. In the last iteration each node stores the survivor index and the 4 deltas (candidate minus survivor, saturated to DW bits).
3. **Serial list search.** This follows the tree-trellis principle of the serial LVA [2]. A path is identified by its end state plus a set of detours. Its cost is the end-metric gap plus the sum of the detour deltas. Children always cost at least as much as their parent, so a best-first search over this tree emits paths in non-decreasing cost order. Since at most LMAX paths are ever emitted, a queue truncated to LMAX entries is enough.
4. **Acceptance.** A path is accepted when S_0 == S_NR (tail-biting) and the CRC syndrome is zero. The frame is declared an erasure after LMAX rejected paths, or if the queue runs empty.
6. **Edge reduction.** Detour candidates whose stored delta exceeds ET are not inserted, which is the hardware form of the edge-reduced sectionalized trellis of Pi and Zhao (IEEE TBC 2025, DOI 10.1109/TBC.2025.3611594). The radix-4 trellis is a sectionalized trellis with section length 2.
5. **Lazy expansion.** The children of a path are inserted only after that path fails. Rank-1 frames therefore cost one traceback and no queue traffic. When the root path fails, its children include the 63 other end states.

Scope note: with WAVA-initialized metrics, the list is ordered by the last-iteration metric. This is the standard hardware approximation of tail-biting ML. The exact TB-ML list decoder of [1] (for example, per-start-state or two-phase search) is a planned variant, and the golden model is structured so that it can be swapped in.

## 1a. Soft-input quantization (milestone M1, closed 2026-12-20)

1. The channel samples y (BPSK, bit 1 -> +1) are scaled by a front-end gain g and quantized to SW bits with a uniform mid-rise quantizer: q = clip(floor((g*y + 1)(2^SW - 1)/2 + 1/2), 0, 2^SW - 1). The top level is reached at |g*y| = 1 - 1/(2^SW - 1). In a receiver, g is set by the AGC.
2. Cause of the earlier loss (g = 1): clipping at |y| = 1 while sigma is about 0.75 at 3 dB (rate 64/144). Evidence: a float decoder fed the same quantized samples loses as much as the fixed-point decoder, and widening DW to 10 and CW to 16 gives the same FER on the same 8,000 frames at 3 dB.
3. Gain sweeps at 3 dB (`model/gain_sweep.py`, 20,000 frames) give g = 0.7 for SW=3 and g = 0.5 for SW=4. Both are the `DEFAULT_GAIN` values in the golden model.
4. Loss against the float SLVD at FER 1e-3 (interpolated from `ber_xcheck.py` runs at 3 and 4 dB): 0.27 dB for SW=3 at g = 1, 0.17 dB for SW=3 at g = 0.7, 0.05 dB for SW=4 at g = 0.5. Model results, not hardware measurements.
5. Hardware cost of SW=4: the input word grows from 12 to 16 bits per radix-4 stage and the radix-4 branch metric from 5 to 6 bits. The 10-bit modulo path metric still covers the bound: the spread is at most 6 x 2 x 15 = 180, plus a radix-4 branch metric of at most 60, which is below 2^9 = 512. The stored deltas (6 bits) and list costs (12 bits) are unchanged.

## 2. Hardware blocks (`rtl/slvd_core.v`)

| Block | Implementation | Size (defaults) |
|---|---|---|
| Input buffer | 36 x 12 b distributed RAM | 432 b LUTRAM |
| BMU | 16 shared radix-4 metrics per cycle, computed one stage ahead and registered (`slvd_bm4.v`) | 16 x 5 b |
| ACS array | 64 radix-4 units, all-pairs 4-way compare, modulo 10 b metrics, 1 stage per cycle | 64 x 4 adders + 6 comparators |
| Delta stage | pipelined 1 cycle behind the ACS, 26 b per state per stage | 2,560 FF of pipeline |
| Delta/decision memory | 36 rows x 1,664 b, simple dual port, `ram_style = "block"`, read enabled only during the list search | 47 RAMB18 = 23.5 RAMB36 (1,664 / 36 b, rounded up) |
| Min tree | 6-cycle iterative pairwise reduction | 64 x 16 b |
| Path store | LMAX x 37 x 6 b distributed RAM | 3,552 b LUTRAM at LMAX=16 |
| Candidate queue | systolic insertion sort, registered insert port, 1 insert or pop per cycle, one generate block per position (`slvd_pq.v`) | LMAX x (12 + 20) b |
| TB + CRC check | combinational: start == end state, XOR of 64 constant CRC columns | 1 cycle |

## 3. Cycle budget

| Event | Cycles |
|---|---|
| Load | NR = 36 beats |
| Forward | IW x NR = 72, plus 1 flush |
| Min tree + root | 7 |
| Traceback of a path | (detour stage - 1) <= NR, plus 1 |
| Check | 1 |
| Root expansion (only if path 1 fails) | 64 |
| Expansion of a failed path | 4 x (detour stage - 1) <= 128 |
| Pop | 1 |

A rank-1 frame takes 118 cycles after loading (k=64, N=72). The golden model reproduces out_cycles exactly for every frame (`decode().cycles`, checked by the testbench), `worst_case_cycles()` gives the bound for a list cap (2942 cycles at LMAX=16), and `list_cycles()` models engines with parallel insert ports.

## 4. Roadmap toward the TCAS-I evaluation checklist

1. Run Vivado OOC on xc7z020clg400-1 and record f_max, LUT/FF/BRAM and power. If the 64-unit radix-4 ACS limits timing, add retiming or a compare-select pipeline.
2. Frame-level decoupling: double-buffer the input and the delta memory so that frame n+1's forward pass overlaps frame n's list search, joined by a FIFO. This is the queueing model in the paper framing.
3. Raise the expansion rate to 3 inserts per cycle (3 parallel queue insert ports or a tree), which cuts expansion to about 1 cycle per stage.
4. Overlap loading with the first forward iteration (process stages as they arrive).
5. Done 2026-12-14: DSO CRC 0x145 of [1] for k=64. Open: nu=8 codes and k in {32, 128} with their DSO CRCs.
6a. Done 2026-12-20: soft-input quantization (section 1a). Open: choose SW=3 or SW=4 as the paper default after Vivado reports the cost of the wider input.
6. Zynq block design: PS, AXI DMA, slvd_axis, PYNQ driver, and on-board latency histograms.
7. Analytical list-rank-to-throughput and latency model, validated against the `out_cycles` measurements.

## 5. Vivado mapping (2026-12-29)

None of these changes alters an output bit or `out_cycles`.

1. **Branch metrics one stage ahead.** The next stage's symbols are already in the input buffer, so its 16 metrics are registered (`bmv`). The ACS loop holds only adder, compare and select.
2. **List engine prefetch.** Traceback keeps the current state in a register (`tb_s`). Expansion fetches the row slice of the next node early (`ex_sl`) and computes the next candidate into a registered insert port (`pq_ins*`). This splits block RAM -> 64:1 mux -> adder -> 16 comparators into three cycles that overlap with existing ones.
3. **No variable part-select with a stride of 6, 10 or 26 bits.** Selections go through arrays, so they elaborate to 4:1, 37:1 and 64:1 muxes instead of wide shifters. Yosys 0.33 ran out of memory (7 GB cap) on the earlier RTL and finishes the current one in about 70 s with 0.45 GB.
4. **Memories.** The RAM style is set explicitly, and the read port of the delta memory is off while it is written.
5. **Reset.** Synchronous, on control registers only.
6. **Output stream.** `m_axis_tdata` is 128 bits (`OW`). AXI DMA supports stream widths of 8 to 1,024 bits in powers of two (AMD PG021), so the earlier 88-bit word could not connect directly.
7. **Parameter checks.** An illegal parameter set stops elaboration on a missing module named after the violated rule, for example `slvd_ERROR_LMAX_must_be_1_to_128`.
8. **Constraints.** `synth_ooc.tcl` passes the requested period to synthesis as well (before, synthesis always saw 10 ns), sets a 2 ns boundary budget and fails if setup or hold is not met.

Open-source estimate for the defaults (Yosys 0.33, `synth_xilinx`, not Vivado): about 14,800 LUTs including LUTRAM (28% of a Zynq-7020), 5,143 FFs (5%), 47 RAMB18 (17% of the block RAM). Vivado utilization, timing and power are still to be run.

## Sources

See the README sources list. [1] Yang et al. 2022; [2] Seshadri and Sundberg 1994; [3] Shao, Lin and Fossorier 2003.
