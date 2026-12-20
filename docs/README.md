# PST-SLVD: Project Documentation

**Project:** FPGA-Based High-Throughput Viterbi Decoder Using Parallel State Transition Architecture
**Research focus:** A parallel-state-transition serial list Viterbi decoder (PST-SLVD) for CRC-aided tail-biting convolutional codes (CRC-TBCC)
**Target platform:** AMD/Xilinx Zynq-7020 (primary). Kintex-7 / UltraScale+ and ASIC are stretch targets.
**Target venue:** IEEE Transactions on Circuits and Systems I: Regular Papers (JCR 2026 Q1)
**Document date:** 2026-12-13, status updated 2026-12-20. **Status:** RTL, golden model and bit-true regression are in this repository (see the top-level README). Vivado implementation and on-board runs are still pending. All numbers below are design targets or analytical estimates, not measurements.

Companion slide deck: [`PST-SLVD_overview.pptx`](PST-SLVD_overview.pptx). Diagram sources: [`images/`](images/).

---

## Contents

1. [Project summary](#1-project-summary)
2. [Convolutional codes and the encoder](#2-convolutional-codes-and-the-encoder)
3. [The Viterbi algorithm and the trellis](#3-the-viterbi-algorithm-and-the-trellis)
4. [The add-compare-select (ACS) unit](#4-the-add-compare-select-acs-unit)
5. [Parallel state transition: radix-4 look-ahead](#5-parallel-state-transition-radix-4-look-ahead)
6. [Path-metric arithmetic: modulo normalization](#6-path-metric-arithmetic-modulo-normalization)
7. [Survivor memory and traceback](#7-survivor-memory-and-traceback)
8. [Tail-biting convolutional codes](#8-tail-biting-convolutional-codes)
9. [CRC-aided serial list Viterbi decoding](#9-crc-aided-serial-list-viterbi-decoding)
10. [PST-SLVD hardware architecture](#10-pst-slvd-hardware-architecture)
11. [Latency and throughput model](#11-latency-and-throughput-model)
12. [Zynq-7020 system mapping](#12-zynq-7020-system-mapping)
13. [Verification and measurement plan](#13-verification-and-measurement-plan)
14. [Research contribution and positioning](#14-research-contribution-and-positioning)
15. [Glossary](#15-glossary)
16. [References](#16-references)

---

## 1. Project summary

1. **Problem.** 5G-Advanced and 6G ultra-reliable low-latency links carry short packets (tens to a few hundred bits). At these lengths a code must come close to finite-blocklength limits and decode with low latency.
2. **Code family.** CRC-aided tail-biting convolutional codes decoded by serial list Viterbi decoding (SLVD) come within fractions of a dB of the random-coding union (RCU) bound at k = 64 [10].
3. **Gap.** List Viterbi hardware exists only in the *parallel* list form, whose area grows with the worst-case list size [11][12]. No hardware serial list Viterbi decoder was found in the literature search ([16], project notes).
4. **Approach.** A radix-4 (parallel-state-transition) wrap-around Viterbi forward pass, a serial next-best-path engine with a hardware priority queue, a pipelined CRC check with a list cap L_max, and FIFO decoupling between the forward pass and the list search.
5. **Theory.** The list rank is a random variable whose distribution depends on SNR [10]. An analytical service-time model turns that distribution into sustained throughput, tail latency, FIFO depth and erasure rate.
6. **Baseline spec.** Rate 1/2, K = 7, generators 171/133 (octal), 3-bit soft input (4-bit verified as an option), radix-4 ACS, modulo path metrics, BRAM-based survivor storage.

![System overview](images/01_system_overview.png)
*Figure 1. System view on the Zynq-7020. The ARM processing system streams soft inputs through AXI DMA into the decoder in the programmable logic and reads back decoded bits or an erasure flag.*

---

## 2. Convolutional codes and the encoder

1. A rate-1/2 convolutional encoder emits two coded bits for each information bit. Each output bit is the XOR of the current input and selected past inputs.
2. The constraint length K = 7 means the output depends on the current bit and the 6 previous bits. The 6 delay cells hold the encoder **state**, so there are 2^(K-1) = 64 states.
3. The generator polynomials 171 and 133 (octal) are the industry-standard K = 7 pair used in many systems, including IEEE 802.11a/g. Their free distance is d_free = 10 [15].
4. 171 (octal) = 1111001 (binary): c0 taps u[n], D1, D2, D3, D6. 133 (octal) = 1011011: c1 taps u[n], D2, D3, D5, D6.

![K=7 encoder](images/02_encoder_k7.png)
*Figure 2. Rate-1/2, K = 7 encoder with generators 171/133 (octal).*

---

## 3. The Viterbi algorithm and the trellis

1. The **trellis** unrolls the encoder state machine over time. Each column is one time step, each node is a state, and each edge is a state transition labelled with the coded bits it emits.
2. Every encoded message is one path through the trellis. Decoding means finding the path whose coded bits are closest to the received soft values.
3. The Viterbi algorithm [1][2] finds that maximum-likelihood path with dynamic programming. At each step and for each state it keeps only the best incoming path (the **survivor**), because any longer path through that state must extend the survivor to be optimal.
4. Per step the work is constant: 2^(K-1) states, two incoming branches each. Total cost is linear in the message length.
5. Three quantities drive the algorithm:
   1. **Branch metric (BM):** distance between the received soft symbols and the branch label.
   2. **Path metric (PM):** accumulated metric of the survivor ending in a state.
   3. **Decision bit:** which of the incoming branches won, stored for the traceback.

![Trellis](images/03_trellis_k3.png)
*Figure 3. A 4-state (K = 3, generators 7/5) trellis, used here only because it fits on a page. The green path is the encoding of message 1 0 1 1 0 0. The K = 7 decoder has 64 states per column.*

---

## 4. The add-compare-select (ACS) unit

1. The core recursion for state j at step t is: PM_t[j] = min over predecessors p of ( PM_{t-1}[p] + BM_t[p -> j] ).
2. In hardware this is the **ACS** operation: add the branch metrics, compare the candidates, select the smaller one, and emit a decision bit.
3. For K = 7 the trellis decomposes into 32 **butterflies**. States 2j and 2j+1 feed states j and j+32, so one butterfly computes two new path metrics from two old ones and shares the branch metrics.
4. The ACS is a feedback loop: the result of step t is the input of step t+1. Its add-compare-select delay is the **ACS bottleneck** that limits the clock rate of any Viterbi decoder [3].
5. A fully parallel decoder instantiates all 64 ACS units, one per state. This is the "parallel state transition" in the project title: all state updates of one trellis stage complete in a single clock.

![ACS butterfly](images/04_acs_butterfly.png)
*Figure 4. Radix-2 ACS butterfly for K = 7.*

---

## 5. Parallel state transition: radix-4 look-ahead

1. Because the ACS loop cannot be pipelined, throughput per clock is raised by **look-ahead**: process two trellis stages per clock by collapsing them into one radix-4 stage [3][4].
2. In a radix-4 stage each state has 4 predecessors instead of 2. The ACS adds 4 candidates and performs a 4-way compare.
3. Effect on the design:
   1. Information bits per clock: 2 instead of 1 (per decoder core).
   2. Critical path: longer (a 4-way compare instead of 2-way), so f_max drops, but the net throughput gain is typically well above 1x. Black and Meng reported a radix-4 VLSI decoder that reached 140 Mb/s [4].
   3. Area: about double the adders and comparators per state.
4. Radix-4 is the project's default. Radix-2 is kept as an ablation baseline (TCAS-I reviewers will ask for it).
5. The 4-way compare can be built as a tree of two 2-way compares, or as six parallel pairwise compares with a one-hot select. The second option is shorter on FPGA fabric. The choice is a design-space parameter.

![Radix-2 vs radix-4](images/05_radix2_vs_radix4.png)
*Figure 5. Left: two radix-2 stages take two clocks. Right: one radix-4 stage covers the same two trellis steps in one clock, with four branches entering each state.*

---

## 6. Path-metric arithmetic: modulo normalization

1. Path metrics grow without bound. Subtracting the minimum metric each step costs a 64-input minimum search inside the ACS loop.
2. **Modulo (two's-complement wrap-around) arithmetic** removes that cost [5][6]. Metrics overflow freely, and comparisons use the sign of the modular difference.
3. The comparison is correct as long as the spread between any two live metrics stays below 2^(b-1), where b is the metric width.
4. For K = 7 the spread is bounded by Δmax ≤ (K-1)·BM_max [5]. With 3-bit soft input, BM_max = 2·7 = 14 per branch, so Δmax ≤ 84. The width b ≥ ⌈log2(Δmax + 2·BM_max)⌉ + 1 = 8 bits. With 4-bit input, Δmax ≤ 180 and b ≥ 10. The RTL uses b = 10 (PMW), which covers both widths; the bit-true regression against the unbounded golden model confirms it for SW = 3 and SW = 4.

![Modulo metrics](images/10_modulo_metrics.png)
*Figure 6. Modulo path metrics on a circle of size 2^b.*

---

## 7. Survivor memory and traceback

1. The decisions identify the survivor but not the bits. The bits come from a **traceback**: start at the best end state and follow stored decisions backward [7].
2. Two classic options [7]:
   1. **Register exchange.** Each state holds its full survivor bit vector. Fast, but area and wiring grow with states times depth.
   2. **Traceback in RAM.** Decisions are written to memory (one 64-bit word per stage, or 128 bits per radix-4 stage) and read backward. Area-efficient and a good match for FPGA block RAM.
3. **Continuous-stream mode** (the baseline decoder from the development plan): a sliding window with a traceback depth of about 5K to 6K stages for unpunctured rate 1/2, and P = 4 parallel cores for throughput.
4. **Frame mode** (the SLVD research decoder): frames are short (k + CRC bits), so the entire frame's decisions fit in one BRAM, and no truncation loss arises. The same memory also holds the metric differences that the list search needs (Section 9).

---

## 8. Tail-biting convolutional codes

1. A zero-terminated code appends K-1 = 6 tail bits to return the encoder to state 0. For a 64-bit message at rate 1/2 that is a rate loss of 6/70, about 9 percent.
2. A **tail-biting** code instead initializes the encoder with the last K-1 message bits. The start state equals the end state, so no tail bits are sent and the trellis becomes a circle.
3. The decoder does not know the start state. Exact ML decoding would run 64 Viterbi passes, one per start state.
4. The **wrap-around Viterbi algorithm (WAVA)** [8] runs the trellis repeatedly, initializing each pass with the final metrics of the previous pass. It stops when the best survivor is tail-biting (start = end) or after I_max iterations. The iteration cap I_max is a design parameter; [8] shows that a small number of iterations gives near-ML performance.
5. In hardware, each wrap-around iteration reuses the same radix-4 ACS array. Iteration count is a runtime parameter.

![Tail-biting](images/06_tail_biting.png)
*Figure 7. The tail-biting trellis is circular. WAVA iterates around it until a tail-biting survivor wins.*

---

## 9. CRC-aided serial list Viterbi decoding

1. **CRC-aided coding.** The transmitter appends an m-bit CRC to k information bits before tail-biting encoding. The receiver accepts a decoded word only if its CRC checks.
2. **List Viterbi decoding** [9] produces not just the best path but the 2nd, 3rd, ..., l-th best paths. Two forms exist:
   1. **Parallel LVA (PLVA):** keeps the L best paths into every state at every step. Cost grows with L in area and time, for every frame [9][11].
   2. **Serial LVA (SLVA):** runs one Viterbi pass, then produces the next-best path only when the current one fails the CRC [9].
3. For each later path, SLVA looks at **detours**: points where a competing path merged into the current best path. The cost of a detour is the stored metric difference at the merge point. The cheapest unused detour gives the next-best path.
4. Decoding stops at the first path that passes the CRC (accept), or when the list reaches L_max (declare an erasure).
5. **Why serial wins on average:** the expected list rank E[l] tends to 1 at high SNR [10], so the average work is close to one Viterbi pass plus one CRC check. The worst case is L_max paths.
6. **Performance.** Yang, Liang, Pan and Wesel showed that several CRC-TBCCs at k = 64 approach the RCU bound and some exceed it at moderate SNR [10].
7. **The hardware problem.** Serial list decoding has variable latency per frame, which a fixed-rate hardware pipeline cannot absorb without analysis. This is the gap the project addresses.

![SLVD flow](images/07_slvd_flow.png)
*Figure 8. Control flow of CRC-aided serial list Viterbi decoding.*

---

## 10. PST-SLVD hardware architecture

The proposed decoder has two units joined by a buffer.

1. **Forward-pass unit.**
   1. Branch-metric unit for 3-bit soft input.
   2. 64-state radix-4 ACS array (all states updated in parallel, two trellis steps per clock).
   3. Modulo path-metric registers.
   4. Wrap-around control (iteration counter, tail-biting check, I_max).
   5. Writes decisions and per-stage merge-metric differences into a ping-pong frame buffer in BRAM.
2. **List unit (1 to E engines).**
   1. **Detour candidate generator:** reads metric differences along the current path and inserts candidate detours.
   2. **Pipelined heap (priority queue):** returns the cheapest detour in a fixed number of cycles per operation.
   3. **Traceback of the l-th path:** reconstructs the candidate bit sequence from the decisions and the chosen detour.
   4. **CRC-m check:** a bit-parallel LFSR that checks the candidate in a few cycles. On failure the heap supplies the next detour.
3. **Frame-level decoupling.** The ping-pong buffer (or a deeper FIFO of frames) lets frame n+1's forward pass run while frame n's list search continues. The variable list rank becomes a queueing problem with a bounded buffer.
4. **List cap.** L_max turns an unresolved search into an erasure flag. This bounds worst-case latency at a known cost in erasure rate.
5. **Parameterization.** States (64 to 256), radix (2 or 4), L_max, number of list engines E, and FIFO depth are generator parameters.

![PST-SLVD architecture](images/08_pst_slvd_architecture.png)
*Figure 9. PST-SLVD block diagram.*

![Pipeline timing](images/09_pipeline_timing.png)
*Figure 10. Illustrative schedule (not measured). Most frames need one list path. Frame 2 needs six, and the FIFO absorbs the delay while the forward unit keeps working.*

---

## 11. Latency and throughput model

All quantities below are analytical. The model is to be validated against cycle-accurate simulation and on-board measurement.

1. **Notation.** N = k + m trellis stages per frame; f = clock frequency; I = wrap-around iterations; l = list rank of a frame (random); C_path = cycles to produce and CRC-check one extra path.
2. **Forward-pass service time** (radix-4): C_fwd = I · N / 2 cycles.
3. **List service time:** S_list = C_crc + (l - 1) · C_path, capped at l = L_max.
4. **Sustained throughput** (one forward unit, E list engines): T = f · k / max( C_fwd, E[S_list] / E ). The FIFO handles the variance; the mean sets the rate.
5. **Tail latency.** Latency percentiles (99th, 99.9th) follow from the distribution of l at each SNR. That distribution is measured in software with at least 10^6 frames per SNR point.
6. **FIFO depth.** The depth D that keeps overflow probability below a target ε comes from a queueing model (D/G/1-style with the list-rank service distribution). Overflow is avoided by design; L_max provides the hard bound.
7. **Erasure trade-off.** P(erasure) = P(l > L_max) plus the CRC-failure share. Lower L_max gives lower worst-case latency and a higher erasure rate.
8. **Example of the formula only (not a result).** k = 64, m = 10, N = 74, I = 2, f = 150 MHz: C_fwd = 74 cycles, so the forward unit alone supports about 150e6 · 64 / 74 ≈ 130 Mb/s per instance. Several instances can be placed side by side on the Zynq-7020; how many fit is a synthesis result.

---

## 12. Zynq-7020 system mapping

1. **Device resources (XC7Z020):** 53,200 LUTs, 106,400 flip-flops, 140 block RAMs of 36 Kb (4.9 Mb total), 220 DSP slices, and a dual-core ARM Cortex-A9 processing system [13].
2. **Mapping.**
   1. ACS array, branch metrics, heap and CRC: LUT and flip-flop fabric. DSP slices are not needed for 9-bit adds.
   2. Decisions and metric differences: BRAM, one ping-pong pair per forward unit.
   3. Data movement: AXI DMA (MM2S for soft inputs, S2MM for decoded bits) over an AXI4 high-performance port to DDR3 [14].
   4. Control and statistics (L_max, iteration cap, list-rank histogram counters, erasure counts): AXI4-Lite registers.
3. **Software side.** A bare-metal or Linux program on the Cortex-A9 generates or loads test frames, starts DMA transfers, and collects FER, list-rank and latency statistics.
4. **Timing target.** 150 MHz for the radix-4 ACS on the -1 speed grade is an initial target, to be confirmed by post-route timing.

---

## 13. Verification and measurement plan

1. **Golden model.** Python reference: encoder, CRC, AWGN/BPSK channel, front-end gain and 3- or 4-bit quantizer, floating-point WAVA + SLVA, and a bit-exact fixed-point model that mirrors the RTL.
2. **Unit tests.** Branch metrics, ACS (including modulo wrap at the metric boundary), heap ordering, traceback, CRC, each against the golden model.
3. **Top-level tests.** Random frames at several SNRs. Decoded bits, list rank and erasure flags must match the bit-exact model exactly.
4. **Implementation.** Vivado synthesis and place-and-route; post-route f_max; LUT/FF/BRAM/DSP; power from switching activity (SAIF) captured on real decoding traffic.
5. **On board.** DMA-driven runs on the Zynq-7020 with ILA probes; measured throughput and per-frame latency histograms.
6. **Coding performance.** FER and undetected-error rate versus Eb/N0, with at least 100 frame errors per point, compared with the RCU bound and with floating-point SLVD.
7. **Model validation.** Predicted versus measured mean throughput, latency percentiles and FIFO occupancy.

![Verification flow](images/11_verification_flow.png)
*Figure 11. Verification flow from golden model to board.*

---

## 14. Research contribution and positioning

1. **Claimed contributions** (from the Step 4 framing, project file `q1-incubation-step4-slvd.md`):
   1. The first hardware architecture for **serial** list Viterbi decoding of CRC-TBCC. The claim is limited to serial list; parallel list hardware exists [11][12].
   2. An analytical model linking the SNR-dependent list-rank distribution to throughput, latency percentiles, FIFO depth and erasure rate.
   3. A latency-bounded decoding policy (joint L_max and FIFO depth).
   4. An open parameterized RTL generator with design-space exploration.
   5. FPGA (and, as a stretch, ASIC) results compared with parallel list Viterbi [11][12] and WAVA at matched FER.
2. **Baselines.** Parallel list decoding in TCAS-I 2017 [11]; FPGA P-LVD on ZCU106, limited to list size 64 [12]; WAVA without list decoding [8].
3. **Main risks.** Throughput must beat parallel list at matched FER; the low-SNR list-rank tail must be handled convincingly; TCAS-I reviewers may ask for ASIC numbers.
4. **Supporting literature review:** Claude Doc "IEEE papers: parallel high-throughput Viterbi decoders" [16].

---

## 15. Glossary

1. **ACS:** add-compare-select, the per-state Viterbi update.
2. **BM / PM:** branch metric / path metric.
3. **CRC-TBCC:** CRC-aided tail-biting convolutional code.
4. **Erasure:** frame declared undecodable when no list path passes the CRC within L_max.
5. **L_max:** list cap, the maximum number of paths tried per frame.
6. **List rank l:** index of the first path that passes the CRC.
7. **PLVA / SLVA:** parallel / serial list Viterbi algorithm.
8. **Radix-4:** two trellis stages merged into one, four branches per state.
9. **RCU bound:** random-coding union bound on the best achievable error rate at finite blocklength.
10. **WAVA:** wrap-around Viterbi algorithm for tail-biting codes.

---

## 16. References

1. A. J. Viterbi, "Error bounds for convolutional codes and an asymptotically optimum decoding algorithm," *IEEE Trans. Inf. Theory*, vol. 13, no. 2, pp. 260-269, 1967. DOI 10.1109/TIT.1967.1054010.
2. G. D. Forney, "The Viterbi algorithm," *Proc. IEEE*, vol. 61, no. 3, pp. 268-278, 1973. DOI 10.1109/PROC.1973.9030.
3. G. Fettweis and H. Meyr, "Parallel Viterbi algorithm implementation: breaking the ACS-bottleneck," *IEEE Trans. Commun.*, vol. 37, no. 8, pp. 785-790, 1989. DOI 10.1109/26.31176.
4. P. J. Black and T. H. Meng, "A 140-Mb/s, 32-state, radix-4 Viterbi decoder," *IEEE J. Solid-State Circuits*, vol. 27, no. 12, pp. 1877-1885, 1992. DOI 10.1109/4.173118.
5. C. B. Shung, P. H. Siegel, G. Ungerboeck and H. K. Thapar, "VLSI architectures for metric normalization in the Viterbi algorithm," *Proc. IEEE ICC*, 1990.
6. A. P. Hekstra, "An alternative to metric rescaling in Viterbi decoders," *IEEE Trans. Commun.*, vol. 37, no. 11, pp. 1220-1222, 1989. DOI 10.1109/26.46516.
7. G. Feygin and P. G. Gulak, "Architectural tradeoffs for survivor sequence memory management in Viterbi decoders," *IEEE Trans. Commun.*, vol. 41, no. 3, pp. 425-429, 1993.
8. R. Y. Shao, S. Lin and M. P. C. Fossorier, "Two decoding algorithms for tailbiting codes," *IEEE Trans. Commun.*, vol. 51, no. 10, pp. 1658-1665, 2003.
9. N. Seshadri and C.-E. W. Sundberg, "List Viterbi decoding algorithms with applications," *IEEE Trans. Commun.*, vol. 42, no. 2/3/4, pp. 313-323, 1994.
10. H. Yang, E. Liang, M. Pan and R. D. Wesel, "CRC-aided list decoding of convolutional codes in the short blocklength regime," *IEEE Trans. Inf. Theory*, 2022. DOI 10.1109/TIT.2022.3150717. https://arxiv.org/abs/2104.13905
11. Wang et al., "Parallel list decoding of convolutional codes: algorithm and implementation," *IEEE Trans. Circuits Syst. I*, vol. 64, no. 10, 2017. DOI 10.1109/TCSI.2017.2695536.
12. Hulse, "FPGA implementation of decoders for CRC-aided tail-biting convolutional codes," M.S. thesis, UCLA, 2022. https://escholarship.org/content/qt9rh9p8mn/qt9rh9p8mn.pdf
13. AMD (Xilinx), *Zynq-7000 SoC Data Sheet: Overview* (DS190). https://docs.amd.com/v/u/en-US/ds190-Zynq-7000-Overview
14. AMD (Xilinx), *AXI DMA LogiCORE IP Product Guide* (PG021). https://docs.amd.com/r/en-US/pg021_axi_dma
15. S. Lin and D. J. Costello, *Error Control Coding*, 2nd ed., Pearson, 2004 (tables of optimum rate-1/2 convolutional codes).
16. Project literature report, "IEEE papers: parallel high-throughput Viterbi decoders," https://claude.ai/artifact/ACFmZMixEYbYYbMXw4ZWJ1 ; project notes `viterbi-q1/niche-comparison.md` and `viterbi-q1/q1-incubation-step4-slvd.md`.
