"""Generate RTL test vectors from the golden model.

Writes, into the output directory:
  sym.hex      NR lines per frame, each 4*SW bits (first symbol in the MSBs)
  exp.hex      one line per frame: {cycles[15:0], erasure, rank[7:0], data[K-1:0]}
               (data bit i = u_i; cycles = expected out_cycles from the cycle model)
  params.vh    Verilog localparams matching the vectors

Usage: python3 model/gen_vectors.py --out sim/vectors --frames 400 --seed 1
"""
import argparse
import os

import numpy as np

from slvd_golden import Params, decode, default_gain, make_frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sim/vectors")
    ap.add_argument("--frames", type=int, default=400)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--lmax", type=int, default=16)
    ap.add_argument("--iw", type=int, default=2)
    ap.add_argument("--sw", type=int, default=3, help="soft symbol width")
    ap.add_argument("--gain", type=float, default=None, help="front-end gain (default: Params.GAIN for SW=3, 0.5 for SW=4)")
    ap.add_argument("--et", type=int, default=-1, help="edge-reduction threshold, -1 = off")
    ap.add_argument("--snrs", default="none,4,3,2,1.5,1,0.5,0",
                    help="comma list of Eb/N0 in dB; 'none' = noiseless")
    a = ap.parse_args()
    P = Params(LMAX=a.lmax, IW=a.iw, ET=a.et, SW=a.sw, GAIN=default_gain(a.sw, a.gain))
    rng = np.random.default_rng(a.seed)
    snrs = [None if s == "none" else float(s) for s in a.snrs.split(",")]
    os.makedirs(a.out, exist_ok=True)
    hist = {}
    with open(os.path.join(a.out, "sym.hex"), "w") as fs, open(os.path.join(a.out, "exp.hex"), "w") as fe:
        for f in range(a.frames):
            snr = snrs[f % len(snrs)]
            data, sym = make_frame(rng, P, snr)
            r = decode(sym, P)
            for j in range(P.NR):
                w = 0
                for i in range(4):
                    w = (w << P.SW) | int(sym[4 * j + i])
                fs.write(f"{w:0{(4 * P.SW + 3) // 4}x}\n")
            d = 0
            for i, b in enumerate(r.data):
                d |= int(b) << i
            e = (r.cycles << (9 + P.K)) | (int(r.erasure) << (8 + P.K)) | (r.rank << P.K) | d
            fe.write(f"{e:0{(P.K + 25 + 3) // 4}x}\n")
            key = "erasure" if r.erasure else f"rank{r.rank}"
            hist[key] = hist.get(key, 0) + 1
    with open(os.path.join(a.out, "params.vh"), "w") as fp:
        fp.write(f"localparam NFRAMES = {a.frames};\n")
        fp.write(f"localparam P_N = {P.N};\nlocalparam P_CRCW = {P.CRCW};\n")
        fp.write(f"localparam [P_CRCW:0] P_CRC_POLY = {P.CRCW + 1}'h{P.CRC_POLY:x};\n")
        fp.write(f"localparam P_IW = {P.IW};\nlocalparam P_LMAX = {P.LMAX};\n")
        fp.write(f"localparam P_SW = {P.SW};\nlocalparam P_DW = {P.DW};\nlocalparam P_CW = {P.CW};\n")
        fp.write(f"localparam P_ET = {P.ETV};\n")
        fp.write(f"// front-end gain {P.GAIN}\n")
    print("golden outcome histogram:", dict(sorted(hist.items())))


if __name__ == "__main__":
    main()
