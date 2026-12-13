# FPGA-Based High-Throughput Viterbi Decoder Using Parallel State Transition Architecture

RTL, bit-true golden model and testbenches for a **parallel-state-transition serial list Viterbi decoder (PST-SLVD)** for CRC-aided tail-biting convolutional codes (CRC-TBCC), targeting a Zynq-7020 (PYNQ-Z2 / ZedBoard).

## Status

1. Python golden model of the full decoder: tail-biting encoder, CRC, radix-4 wrap-around forward pass, serial list search with CRC and tail-biting checks.
2. Synthesizable Verilog-2005 RTL: 64 parallel radix-4 ACS units, a decision/delta BRAM, a min-metric tree, a serial list engine and a bounded sorted candidate queue. An AXI4-Stream wrapper is included.
3. Self-checking testbench. Golden-model vectors run through the RTL with random input gaps and output back-pressure, and every frame is compared bit for bit.
4. Verified: 3000 frames (LMAX=16, IW=2) and 1500 frames (LMAX=64, IW=3) at Eb/N0 from 0 to 4 dB plus noiseless frames, with 0 mismatches. Every list rank from 1 to 16 and the erasure path were exercised.
5. Not yet done: Vivado synthesis and timing closure (scripts are provided but have not been run here), on-board measurement, and frame-level decoupling (the forward pass of frame n+1 overlapping the list search of frame n).

## Code and decoder parameters (defaults)

| Parameter | Value |
|---|---|
| Code | rate 1/2, K=7 (64 states), G = 171, 133 (octal), tail-biting |
| Block | N = 64 trellis bits = 56 data + 8 CRC bits |
| CRC | 0x107 (x^8+x^2+x+1), a **placeholder**; replace with the DSO CRC for this code from Yang et al. [1] [verify] |
| Soft input | 3-bit unsigned per coded bit |
| Forward pass | radix-4, IW=2 wrap-around iterations, 10-bit modulo path metrics |
| Stored deltas | 6-bit saturating, 4 per node per radix-4 stage |
| List | LMAX=16 (cap), 12-bit saturating path cost |

## Repository layout

| Path | Content |
|---|---|
| `model/slvd_golden.py` | bit-true golden model |
| `model/test_golden.py` | model self-checks |
| `model/gen_vectors.py` | RTL test-vector generator |
| `model/fer_sim.py` | FER / UER / list-rank Monte Carlo |
| `rtl/slvd_bm4.v` | radix-4 branch-metric unit (16 shared metrics) |
| `rtl/slvd_pq.v` | bounded sorted candidate queue (1 insert or pop per cycle) |
| `rtl/slvd_core.v` | decoder core |
| `rtl/slvd_axis.v` | AXI4-Stream wrapper |
| `tb/tb_slvd_core.v` | self-checking testbench |
| `sim/Makefile` | regression flow |
| `fpga/zynq7020/` | Vivado OOC synthesis/implementation and IP-packaging scripts |
| `docs/architecture.md` | architecture, cycle budget, roadmap |

## Running

Requirements: Python 3 with numpy, and Verilator 5.x (`--timing` support). Icarus Verilog 12 also works through `make run-iverilog`, but it is about 1000 times slower on this design.

```sh
make -C sim model-test                  # golden-model self-checks
make -C sim FRAMES=2000 SEED=1          # bit-true RTL regression
make -C sim clean && make -C sim FRAMES=1000 LMAX=64 IW=3
make -C sim lint                        # Verilator lint of the AXI wrapper + core
python3 model/fer_sim.py --snrs 1,2,3,4 --frames 5000
vivado -mode batch -source fpga/zynq7020/synth_ooc.tcl     # Zynq-7020 OOC P&R
vivado -mode batch -source fpga/zynq7020/package_ip.tcl    # IP for a block design
```

## Measured latency (RTL simulation, cycles)

1. A rank-1 frame takes 106 cycles from the last input beat to the output (2 x 32 forward + 1 flush + 6 min tree + 1 root + 33 traceback + 1 check). Loading takes 32 more beats.
2. At an assumed 100 MHz with no overlap of loading, this gives about 40 Mb/s of information throughput for rank-1 frames. This is a starting point, not a result: f_max has not been measured.
3. Mixed-SNR regression (0 to 4 dB): mean 684 cycles, max 2630 cycles (LMAX=16).

## Sources

1. H. Yang, E. Liang, M. Pan, R. D. Wesel, "CRC-Aided List Decoding of Convolutional Codes in the Short Blocklength Regime," IEEE Trans. Inf. Theory, 2022, DOI 10.1109/TIT.2022.3150717, https://arxiv.org/abs/2104.13905
2. N. Seshadri, C.-E. W. Sundberg, "List Viterbi decoding algorithms with applications," IEEE Trans. Commun., vol. 42, 1994, DOI 10.1109/26.275303 [verify DOI]
3. R. Y. Shao, S. Lin, M. P. C. Fossorier, "Two decoding algorithms for tailbiting codes," IEEE Trans. Commun., vol. 51, no. 10, 2003, DOI 10.1109/TCOMM.2003.818084 [verify DOI] (wrap-around Viterbi, WAVA)
4. P. J. Black, T. H.-Y. Meng, "A 140-Mb/s, 32-state, radix-4 Viterbi decoder," IEEE JSSC, vol. 27, no. 12, 1992, DOI 10.1109/4.173108 [verify DOI] (radix-4 ACS)
5. Wang et al., "Parallel List Decoding of Convolutional Codes: Algorithm and Implementation," IEEE TCAS-I, 2017, DOI 10.1109/TCSI.2017.2695536 (parallel-list baseline)
6. J. Hulse, "FPGA Implementation of Decoders for CRC-Aided Tail-biting Convolutional Codes," UCLA M.S. thesis, 2022, https://escholarship.org/content/qt9rh9p8mn/qt9rh9p8mn.pdf
