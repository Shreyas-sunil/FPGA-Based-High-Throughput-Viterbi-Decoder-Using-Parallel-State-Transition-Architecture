"""Front-end gain sweep for the SW-bit soft quantizer (milestone M1).

  python3 model/gain_sweep.py --snr 3 --sw 3 --gains 0.5,0.6,0.7,0.8,1.0 --frames 16000

Decodes the same noise samples with the bit-true fixed-point SLVD at every
gain and with the floating-point reference, and prints the FER of each with a
95% Wilson interval. The gain that minimises the fixed-point FER is the
DEFAULT_GAIN entry in slvd_golden.py. Model output (target), not a hardware
measurement.
"""
import argparse
import os
from multiprocessing import Pool

import numpy as np

from ber_xcheck import wilson
from slvd_float import decode_float
from slvd_golden import Params, decode, make_frame, quantize


def run(args):
    snr, sw, gains, seed, n, lmax = args
    P = Params(SW=sw, LMAX=lmax)
    rng = np.random.default_rng(seed)
    fe = np.zeros(len(gains) + 1, dtype=np.int64)
    for _ in range(n):
        data, _, y = make_frame(rng, P, snr, return_y=True)
        for i, g in enumerate(gains):
            r = decode(quantize(y, sw, g), P)
            fe[i] += r.erasure or r.data != data
        r = decode_float(y, P)
        fe[-1] += r.erasure or r.data != data
    return fe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, default=3.0)
    ap.add_argument("--sw", type=int, default=3)
    ap.add_argument("--gains", default="0.5,0.6,0.7,0.8,1.0")
    ap.add_argument("--frames", type=int, default=16000)
    ap.add_argument("--lmax", type=int, default=16)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    gains = [float(g) for g in a.gains.split(",")]
    per = -(-a.frames // a.jobs)
    with Pool(a.jobs) as pool:
        fe = sum(pool.map(run, [(a.snr, a.sw, gains, a.seed * 1000 + j, per, a.lmax)
                                for j in range(a.jobs)]))
    n = per * a.jobs
    print(f"Eb/N0={a.snr} dB SW={a.sw} LMAX={a.lmax} frames={n}")
    print("decoder      FER       FER95lo   FER95hi")
    for name, f in zip([f"gain={g:<5}" for g in gains] + ["float     "], fe):
        lo, hi = wilson(int(f), n)
        print(f"{name}  {f / n:.2e}  {lo:.2e}  {hi:.2e}")


if __name__ == "__main__":
    main()
