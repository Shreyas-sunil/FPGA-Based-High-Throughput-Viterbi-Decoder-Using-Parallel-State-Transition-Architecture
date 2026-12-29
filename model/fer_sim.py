"""Monte Carlo FER / list-rank statistics of the bit-true PST-SLVD model.

  python3 model/fer_sim.py --snrs 1,2,3,4 --frames 2000 --lmax 16

Reports, per Eb/N0: FER (frame error = erasure or wrong data), undetected
error rate (UER: accepted but wrong), erasure rate, mean list rank and the
99th percentile of the list rank over decoded frames.
"""
import argparse

import numpy as np

from slvd_golden import Params, decode, default_gain, make_frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snrs", default="1,2,3,4")
    ap.add_argument("--frames", type=int, default=2000)
    ap.add_argument("--lmax", type=int, default=16)
    ap.add_argument("--iw", type=int, default=2)
    ap.add_argument("--sw", type=int, default=3, help="soft symbol width")
    ap.add_argument("--gain", type=float, default=None, help="front-end gain (default: Params.GAIN for SW=3, 0.5 for SW=4)")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    P = Params(LMAX=a.lmax, IW=a.iw, SW=a.sw, GAIN=default_gain(a.sw, a.gain))
    rng = np.random.default_rng(a.seed)
    print("EbN0_dB  FER       UER       erasure   mean_rank  p99_rank  paths_tried_mean")
    for snr in [float(s) for s in a.snrs.split(",")]:
        fe = ue = er = 0
        ranks, tried = [], []
        for _ in range(a.frames):
            data, sym = make_frame(rng, P, snr)
            r = decode(sym, P)
            tried.append(r.paths_tried)
            if r.erasure:
                er += 1; fe += 1
            else:
                ranks.append(r.rank)
                if r.data != data:
                    ue += 1; fe += 1
        n = a.frames
        mr = np.mean(ranks) if ranks else float("nan")
        p99 = np.percentile(ranks, 99) if ranks else float("nan")
        print(f"{snr:6.2f}  {fe/n:.2e}  {ue/n:.2e}  {er/n:.2e}  {mr:9.3f}  {p99:8.1f}  {np.mean(tried):8.3f}")


if __name__ == "__main__":
    main()
