"""FER/BER cross-check: floating-point SLVD vs bit-true fixed-point SLVD vs
plain WAVA (no list, CRC ignored), on identical noise samples.

  python3 model/ber_xcheck.py --snrs 0,1,2,3,4 --min-errors 100 --max-frames 200000 \
      --lmax 16 --jobs 4 --csv results/xcheck_L16.csv

Per Eb/N0 point, frames are simulated until every decoder has at least
--min-errors frame errors or --max-frames is reached. Reported per decoder:
  FER   frame error rate (erasure or wrong data), with 95% Wilson interval
  UER   undetected error rate (accepted but wrong)
  BER   bit error rate; an erased frame counts K/2 bit errors (random guess)
The fixed-point loss is read off as the Eb/N0 gap between the float and
fixed FER curves at a target FER (see --target-fer).
"""
import argparse
import csv
import math
import os
from multiprocessing import Pool

import numpy as np

from slvd_float import decode_float
from slvd_golden import Params, decode, default_gain, make_frame

DECODERS = ("float", "fixed", "wava")


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def run_chunk(args):
    snr, nframes, seed, pd = args
    P = Params(**pd)
    rng = np.random.default_rng(seed)
    st = {d: dict(fe=0, ue=0, er=0, be=0) for d in DECODERS}
    for _ in range(nframes):
        data, sym, y = make_frame(rng, P, snr, return_y=True)
        outs = {
            "fixed": decode(sym, P),
            "float": decode_float(y, P),
            "wava": decode_float(y, P, lmax=1, accept_any=True),
        }
        for name, r in outs.items():
            s = st[name]
            if r.erasure:
                s["er"] += 1
                s["fe"] += 1
                s["be"] += P.K // 2
            else:
                nb = sum(a != b for a, b in zip(r.data, data))
                s["be"] += nb
                if nb:
                    s["fe"] += 1
                    s["ue"] += 1
    return st


def simulate_point(snr, P, a, pool, seed_base):
    tot = {d: dict(fe=0, ue=0, er=0, be=0) for d in DECODERS}
    n = 0
    chunk = a.chunk
    rnd = 0
    pd = dict(N=P.N, CRCW=P.CRCW, CRC_POLY=P.CRC_POLY, IW=P.IW, LMAX=P.LMAX,
              SW=P.SW, GAIN=P.GAIN, DW=P.DW, CW=P.CW, ET=P.ET)
    while n < a.max_frames and min(tot[d]["fe"] for d in DECODERS) < a.min_errors:
        jobs = [(snr, chunk, seed_base + 1000 * rnd + j, pd) for j in range(a.jobs)]
        for st in pool.map(run_chunk, jobs):
            for d in DECODERS:
                for k in tot[d]:
                    tot[d][k] += st[d][k]
        n += chunk * a.jobs
        rnd += 1
    return n, tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snrs", default="0,1,2,3,4")
    ap.add_argument("--min-errors", type=int, default=100)
    ap.add_argument("--max-frames", type=int, default=100000)
    ap.add_argument("--chunk", type=int, default=250)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--lmax", type=int, default=16)
    ap.add_argument("--iw", type=int, default=2)
    ap.add_argument("--sw", type=int, default=3)
    ap.add_argument("--gain", type=float, default=None, help="front-end gain (default: 0.7 for SW=3, 0.5 for SW=4)")
    ap.add_argument("--et", type=int, default=-1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--csv", default="")
    a = ap.parse_args()
    P = Params(LMAX=a.lmax, IW=a.iw, SW=a.sw, ET=a.et, GAIN=default_gain(a.sw, a.gain))
    rows = []
    print(f"k={P.K} N={P.N} CRC=0x{P.CRC_POLY:x} LMAX={P.LMAX} IW={P.IW} SW={P.SW} GAIN={P.GAIN} ET={P.ETV}")
    print("EbN0  dec    frames    FER       FER95lo   FER95hi   UER       BER")
    with Pool(a.jobs) as pool:
        for i, snr in enumerate(float(s) for s in a.snrs.split(",")):
            n, tot = simulate_point(snr, P, a, pool, a.seed * 1_000_000 + i * 100_000)
            for d in DECODERS:
                t = tot[d]
                lo, hi = wilson(t["fe"], n)
                row = dict(ebn0=snr, decoder=d, frames=n, fe=t["fe"], fer=t["fe"] / n,
                           fer_lo=lo, fer_hi=hi, uer=t["ue"] / n, erasure=t["er"] / n,
                           ber=t["be"] / (n * P.K))
                rows.append(row)
                print(f"{snr:4.1f}  {d:5s}  {n:8d}  {row['fer']:.2e}  {lo:.2e}  {hi:.2e}  "
                      f"{row['uer']:.2e}  {row['ber']:.2e}")
    if a.csv:
        os.makedirs(os.path.dirname(a.csv) or ".", exist_ok=True)
        with open(a.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
