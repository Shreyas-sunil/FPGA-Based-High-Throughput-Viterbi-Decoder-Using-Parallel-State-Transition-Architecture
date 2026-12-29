"""Throughput / latency / FIFO-depth model of the PST-SLVD, driven by the
exact cycle model of the bit-true golden model (Result.cycles == RTL
out_cycles, checked frame by frame in tb/tb_slvd_core.v).

  python3 model/latency_model.py --snrs 1,2,3,4 --frames 20000 --lmax 16 --fclk 100

Two schedules are evaluated per Eb/N0:
1. Serial (the current RTL): load NR beats, decode S cycles, 1 output cycle.
   Frame period T = NR + S + 1, so throughput = k * fclk / E[T].
2. Decoupled (target RTL, milestone M3): stage A = load overlapped with the
   forward pass of the previous frame, A = max(NR, IW*NR + 8) cycles fixed;
   stage B = list search, B = S - (IW*NR + 8) cycles, random (or the list
   cycles of an engine with --ports parallel insert ports). A FIFO of
   forward-pass results sits between A and --engines list engines. Arrivals
   are periodic with period A (saturated input), so B is a D/G/E queue:
     waiting time  W_{n+1} = max(0, W_n + B_n - A)          (Lindley)
     sojourn       = A + W + B
     utilization   rho = E[B] / (E * A); stable iff rho < 1
     Kingman approximation (E=1) E[W] ~ rho/(1-rho) * (c_B^2 / 2) * E[B]
   The FIFO occupancy seen by an arrival gives the depth needed for a target
   overflow probability. A frame that would overflow is declared an erasure
   (latency-bounded policy); its rate adds to the FER.
All performance numbers printed here are model outputs (targets), not
measurements on hardware, until f_clk comes from post-route timing.
"""
import argparse

import numpy as np

import heapq

from slvd_golden import Params, decode, default_gain, fwd_cycles, list_cycles, make_frame, worst_case_cycles


def collect(P, snr, frames, seed, ports=1):
    """Returns (out_cycles with the RTL list engine, list cycles with
    `ports` insert ports, ranks)."""
    rng = np.random.default_rng(seed)
    cyc = np.empty(frames, dtype=np.int64)
    lc = np.empty(frames, dtype=np.int64)
    ranks = np.empty(frames, dtype=np.int64)
    for i in range(frames):
        _, sym = make_frame(rng, P, snr)
        r = decode(sym, P)
        cyc[i] = r.cycles
        lc[i] = list_cycles(r, P, ports)
        ranks[i] = r.rank  # 0 = erasure
    return cyc, lc, ranks


def queue_sim(B, A, engines=1):
    """FIFO queue with periodic arrivals (period A) and `engines` identical
    list engines (multi-server Lindley recursion, FCFS). Returns the waiting
    time of each frame and the FIFO occupancy (frames waiting for an engine)
    seen by each arrival."""
    n = len(B)
    W = np.zeros(n)
    start = np.zeros(n)
    free = [0.0] * engines
    heapq.heapify(free)
    for i in range(n):
        arr = i * A
        t = heapq.heappop(free)
        st = max(arr, t)
        start[i] = st
        W[i] = st - arr
        heapq.heappush(free, st + B[i])
    # occupancy at arrival i: earlier frames whose service starts after arr_i
    occ = np.zeros(n, dtype=np.int64)
    for i in range(n):
        arr = i * A
        lo = max(0, i - 4096)
        occ[i] = int(np.sum(start[lo:i] > arr))
    return W, occ


def analyse(P, cyc, lc, fclk_mhz, engines=1):
    NR, F = P.NR, fwd_cycles(P)
    k = P.K
    T_serial = NR + cyc + 1
    thr_serial = k * fclk_mhz / T_serial.mean()            # Mb/s
    A = max(NR, F)
    B = lc.astype(float)
    rho = B.mean() / (A * engines)
    cb2 = B.var() / B.mean() ** 2 if B.mean() > 0 else 0.0
    out = dict(
        mean_cyc=cyc.mean(), p99_cyc=np.percentile(cyc, 99), p999_cyc=np.percentile(cyc, 99.9),
        max_cyc=cyc.max(), bound_cyc=worst_case_cycles(P),
        thr_serial_mbps=thr_serial, A=A, rho=rho, kingman_W=None,
        thr_decoupled_mbps=k * fclk_mhz / max(A, B.mean() / engines))
    if rho < 1:
        out["kingman_W"] = rho / (1 - rho) * cb2 / 2 * B.mean() / engines
        W, occ = queue_sim(B, A, engines)
        soj = A + W + B
        out.update(sim_W=W.mean(), soj_p99=np.percentile(soj, 99), soj_p999=np.percentile(soj, 99.9),
                   occ_p999=np.percentile(occ, 99.9), occ_max=occ.max())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snrs", default="1,2,3,4")
    ap.add_argument("--frames", type=int, default=20000)
    ap.add_argument("--lmax", type=int, default=16)
    ap.add_argument("--iw", type=int, default=2)
    ap.add_argument("--fclk", type=float, default=100.0, help="assumed clock in MHz (target)")
    ap.add_argument("--sw", type=int, default=3, help="soft symbol width")
    ap.add_argument("--gain", type=float, default=None, help="front-end gain (default: 0.7 for SW=3, 0.5 for SW=4)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ports", type=int, default=1, help="queue insert ports (1 = current RTL)")
    ap.add_argument("--engines", type=int, default=1, help="list engines behind the FIFO")
    a = ap.parse_args()
    P = Params(LMAX=a.lmax, IW=a.iw, SW=a.sw, GAIN=default_gain(a.sw, a.gain))
    print(f"k={P.K} NR={P.NR} LMAX={P.LMAX} IW={P.IW} ports={a.ports} engines={a.engines} "
          f"f_clk={a.fclk} MHz (assumed)")
    print("worst-case bound (cycles):", worst_case_cycles(P))
    for i, snr in enumerate(float(s) for s in a.snrs.split(",")):
        cyc, lc, ranks = collect(P, snr, a.frames, a.seed + i, a.ports)
        o = analyse(P, cyc, lc, a.fclk, a.engines)
        print(f"\nEb/N0 {snr:.1f} dB: mean rank {ranks[ranks > 0].mean():.3f}, "
              f"erasure {np.mean(ranks == 0):.2e}")
        print(f"  cycles mean {o['mean_cyc']:.1f}  p99 {o['p99_cyc']:.0f}  p99.9 {o['p999_cyc']:.0f}  "
              f"max {o['max_cyc']}  bound {o['bound_cyc']}")
        print(f"  serial throughput {o['thr_serial_mbps']:.1f} Mb/s (target)")
        print(f"  decoupled: A={o['A']} rho={o['rho']:.3f} throughput {o['thr_decoupled_mbps']:.1f} Mb/s (target)")
        if o["kingman_W"] is not None:
            print(f"  wait: Kingman {o['kingman_W']:.1f}  Lindley {o['sim_W']:.1f} cycles; "
                  f"sojourn p99 {o['soj_p99']:.0f}  p99.9 {o['soj_p999']:.0f}; "
                  f"FIFO occupancy p99.9 {o['occ_p999']:.0f}  max {o['occ_max']}")
        else:
            print("  decoupled schedule unstable at this SNR (rho >= 1)")


if __name__ == "__main__":
    main()
