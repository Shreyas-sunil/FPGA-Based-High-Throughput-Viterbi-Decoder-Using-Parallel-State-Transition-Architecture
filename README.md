# FPGA-Based High-Throughput Viterbi Decoder Using Parallel State Transition Architecture

RTL, bit-true golden model and testbenches for a **parallel-state-transition serial list Viterbi decoder (PST-SLVD)** for CRC-aided tail-biting convolutional codes (CRC-TBCC), targeting a Zynq-7020 (PYNQ-Z2 / ZedBoard).

## Status (2026-12-29)

1. Python golden model of the full decoder: tail-biting encoder, DSO CRC, radix-4 wrap-around forward pass, serial list search with CRC and tail-biting checks, edge-reduction threshold ET, and an exact cycle model of the RTL.
2. Floating-point reference decoder and plain WAVA baseline (`model/slvd_float.py`), FER/BER cross-check with 95% Wilson intervals (`model/ber_xcheck.py`), and a throughput/latency/FIFO-depth model (`model/latency_model.py`).
3. Synthesizable Verilog-2005 RTL: 64 parallel radix-4 ACS units, a decision/delta BRAM, a min-metric tree, a serial list engine and a bounded sorted candidate queue. An AXI4-Stream wrapper is included.
4. Self-checking testbench. Golden-model vectors run through the RTL with random input gaps and output back-pressure. Data, erasure flag, list rank and the cycle count are compared for every frame.
5. Verified in Verilator 5.020 on 2026-12-14: 3000 frames (LMAX=16), 1500 frames (LMAX=64, IW=3), 1500 frames (ET=16), 1000 frames (LMAX=8, ET=8) and 2 x 1000 frames after the lint fix, at Eb/N0 0 to 4 dB plus noiseless frames, with 0 mismatches including out_cycles.
6. Milestone M1 closed on 2026-12-20: the fixed-point FER gap came from clipping the channel samples at |y| = 1, not from metric or delta saturation. A front-end gain before the quantizer (0.7 for 3-bit, 0.5 for 4-bit input) brings the loss at FER 1e-3 from 0.27 dB to 0.17 dB (3-bit) and 0.05 dB (4-bit). See `results/README.md`.
7. Verified in Verilator 5.020 on 2026-12-20 after the candidate-queue clean-up: 2000 frames (defaults), 2000 frames (SW=4), 1000 frames (SW=4, LMAX=64, IW=3), 1000 frames (SW=4, ET=16), 800 frames (LMAX=64, IW=3) and 1000 frames (LMAX=8, ET=8), with 0 mismatches including out_cycles. CI runs the same regression on every push.
8. Prepared for Vivado on 2026-12-29, with unchanged outputs and cycle counts: registered branch-metric lookahead, prefetched list expansion with a registered queue-insert port, plain 64:1 muxes instead of variable part-selects, explicit RAM styles, resets on control registers only, a 128-bit output stream that AXI DMA accepts, and corrected constraints and scripts. Verilator 5.020 regression: 0 mismatches including out_cycles in 7200 frames over 8 configurations, on the core and on the AXI4-Stream wrapper (`make -C sim run-axis`). See `docs/architecture.md`, section 5.
9. Not yet done: Vivado synthesis and timing closure (scripts provided, not run), on-board measurement, frame-level decoupling (milestone M3), parallel queue-insert ports and multiple list engines (modelled in `latency_model.py`, not in RTL), ASIC flow.

All throughput and latency figures in this repository are targets derived from the cycle model at an assumed clock, not measurements, until post-route timing and on-board runs exist.

## Code and decoder parameters (defaults)

| Parameter | Value |
|---|---|
| Code | rate 1/2, nu=6 (64 states), G = 171, 133 (octal), tail-biting |
| Block | k = 64 information bits + 8 CRC bits = N = 72 trellis bits (36 radix-4 stages) |
| CRC | 0x145 (x^8+x^6+x^2+1), DSO CRC for the (133,171) TBCC at k=64 [1, Table III] |
| Soft input | 3-bit unsigned per coded bit (SW parameter; SW=4 verified as an option) |
| Front-end gain | 0.7 for SW=3, 0.5 for SW=4, applied before the quantizer (`Params.GAIN`, AGC in a real receiver) |
| Forward pass | radix-4 (sectionalized trellis, section length 2), IW=2 wrap-around iterations, 10-bit modulo path metrics |
| Stored deltas | 6-bit saturating, 4 per node per radix-4 stage |
| List | LMAX=16 (cap), 12-bit saturating path cost |
| Edge reduction | ET = 63 (off); detours with delta > ET are not inserted [2] |

## Repository layout

| Path | Content |
|---|---|
| `model/slvd_golden.py` | bit-true golden model |
| `model/test_golden.py` | model self-checks |
| `model/gen_vectors.py` | RTL test-vector generator |
| `model/fer_sim.py` | FER / UER / list-rank Monte Carlo |
| `model/slvd_float.py` | floating-point SLVD reference and WAVA baseline |
| `model/ber_xcheck.py` | float vs fixed vs WAVA FER/BER cross-check with confidence intervals |
| `model/gain_sweep.py` | front-end gain sweep for the soft quantizer (M1) |
| `model/latency_model.py` | throughput, latency percentiles, worst-case bound, FIFO depth (D/G/E queue) |
| `results/` | model outputs (targets, not hardware measurements), indexed in `results/README.md` |
| `rtl/slvd_bm4.v` | radix-4 branch-metric unit (16 shared metrics) |
| `rtl/slvd_pq.v` | bounded sorted candidate queue (1 insert or pop per cycle) |
| `rtl/slvd_core.v` | decoder core |
| `rtl/slvd_axis.v` | AXI4-Stream wrapper |
| `tb/tb_slvd_core.v` | self-checking testbench of the core |
| `tb/tb_slvd_axis.v` | self-checking testbench of the AXI4-Stream wrapper |
| `sim/Makefile` | regression flow |
| `fpga/zynq7020/` | Vivado scripts: project creation, OOC synthesis/implementation, IP packaging |
| `docs/architecture.md` | architecture, cycle budget, roadmap |

## Running

Requirements: Python 3 with numpy, and Verilator 5.x (`--timing` support). Icarus Verilog 12 also works through `make run-iverilog`, but it is about 1000 times slower on this design.

```sh
make -C sim model-test                  # golden-model self-checks
make -C sim FRAMES=2000 SEED=1          # bit-true RTL regression
make -C sim clean && make -C sim FRAMES=1000 LMAX=64 IW=3
make -C sim FRAMES=1000 ET=16           # with edge reduction
make -C sim clean && make -C sim FRAMES=1000 SW=4   # 4-bit soft input
make -C sim run-axis FRAMES=2000        # AXI4-Stream wrapper regression
make -C sim clean && make -C sim run-xsim FRAMES=100   # both testbenches in the Vivado simulator
make -C sim lint                        # Verilator lint of the AXI wrapper + core
python3 model/ber_xcheck.py --snrs 1,2,3,4 --min-errors 100 --lmax 16 --sw 3 --csv results/x.csv
python3 model/gain_sweep.py --snr 3 --sw 4 --gains 0.4,0.5,0.6,1.0 --frames 20000
python3 model/latency_model.py --snrs 2,3,4 --frames 20000 --ports 3 --engines 2
python3 model/fer_sim.py --snrs 1,2,3,4 --frames 5000
vivado -mode batch -source fpga/zynq7020/synth_ooc.tcl     # Zynq-7020 OOC P&R at 100 MHz, reports in build/zynq7020
vivado -mode batch -source fpga/zynq7020/synth_ooc.tcl -tclargs xc7z020clg484-1 8.000   # other part / period
make -C sim clean && make -C sim vectors FRAMES=100 && \
  vivado -mode batch -source fpga/zynq7020/create_project.tcl   # GUI project: build/vivado/slvd.xpr
vivado -mode batch -source fpga/zynq7020/package_ip.tcl    # IP for a block design
```

## Cycle counts (RTL simulation, equal to the golden-model cycle model)

1. A rank-1 frame takes 2 x 36 forward + 1 flush + 6 min tree + 1 root + 37 traceback + 1 check = 118 cycles after the last input beat. Loading takes 36 more beats.
2. Worst case at LMAX=16: 2942 cycles (`worst_case_cycles`), reached in simulation.
3. At an assumed 100 MHz, the serial schedule gives about 36 Mb/s of information throughput at 4 dB and 26 Mb/s at 3 dB (targets). The decoupled schedule with 3 insert ports and 2 list engines is input-bound at 80 Mb/s from 3 dB (target, model only).

## Sources

1. H. Yang, E. Liang, M. Pan, R. D. Wesel, "CRC-Aided List Decoding of Convolutional Codes in the Short Blocklength Regime," IEEE Trans. Inf. Theory, 2022, DOI 10.1109/TIT.2022.3150717, https://arxiv.org/abs/2104.13905 (DSO CRC table)
2. D. Pi, S. Zhao, "A Low-Complexity Serial List Viterbi Decoder of CRC-Aided TBCC for Broadcasting Services in 6G," IEEE Trans. Broadcast., 2025, DOI 10.1109/TBC.2025.3611594 (base paper)
3. D. Pi, S. Zhao, "Tail-Biting Convolutional Codes for URLLC: Low-Complexity List Decoding and Rate-Compatible Construction," IEEE Trans. Commun., 2025, DOI 10.1109/TCOMM.2025.3578803
4. W. Sui et al., "CRC-Aided High-Rate Convolutional Codes With Short Blocklengths for List Decoding," IEEE Trans. Commun., 2024, DOI 10.1109/TCOMM.2023.3324370
5. K. Huang, S. Zhao, L. Yin, "Multi-Rate CRC-Aided TBCC via Bit Repetition: Construction and Decoding," IEEE Trans. Commun., 2026, DOI 10.1109/TCOMM.2026.3731769
6. Y. Ren et al., "A Node-Based Polar List Decoder With Frame Interleaving and Ensemble Decoding Support," IEEE TCAS-I, 2024, DOI 10.1109/TCSI.2024.3443598
7. Y. Yue et al., "QFEC: A 9.97 Gb/s Fully Configurable Quad-Mode Decoder for LDPC, Polar, Turbo, and Convolutional Codes," IEEE TCAS-I, 2026, DOI 10.1109/TCSI.2026.3669803
8. F. Christen, D. Nonaca, C. Studer, "Fixed-Throughput GRAND with FIFO Scheduling," arXiv 2502.05124, 2025

The full reference list (22 entries, 20 from 2024 to 2026) is in the development plan.
