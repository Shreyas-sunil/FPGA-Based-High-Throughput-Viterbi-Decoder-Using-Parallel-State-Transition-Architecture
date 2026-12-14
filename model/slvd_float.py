"""Floating-point reference for the PST-SLVD (no quantization, no saturation).

Same algorithm as slvd_golden.decode (WAVA-initialized radix-4 forward pass,
best-first serial list search over (end state, detours), lazy expansion,
LMAX-bounded queue, tail-biting + CRC acceptance), but:
  * branch metrics are correlation metrics on the unquantized channel samples
    y (BPSK, bit 1 -> +1): metric(c) = -y if c == 1 else +y, so smaller is
    better and the ML path minimizes the sum;
  * path metrics, deltas and list costs are float64 with no saturation.
The fixed-point loss of the hardware is measured as the FER gap between this
model and the bit-true golden model on the same noise samples
(model/ber_xcheck.py).

decode_float(..., lmax=1) with accept_any=True gives the plain WAVA decoder
(rank-1 path, CRC ignored): the no-list baseline.
"""
from __future__ import annotations

import bisect

import numpy as np

from slvd_golden import NS, PAT, PRED, Params, Result, crc_ok, pred, states_to_bits


def bm4_float(y4):
    """16 radix-4 correlation branch metrics for one stage (4 samples)."""
    bm = np.zeros(16)
    for p in range(16):
        acc = 0.0
        for i in range(4):
            e = (p >> (3 - i)) & 1
            acc += -y4[i] if e else y4[i]
        bm[p] = acc
    return bm


def forward_float(y, P: Params):
    NR = P.NR
    pm = np.zeros(NS)
    dec = np.zeros((NR + 1, NS), dtype=np.int64)
    delta = np.zeros((NR + 1, NS, 4))
    bms = [bm4_float(y[4 * (j - 1):4 * j]) for j in range(1, NR + 1)]
    for _ in range(P.IW):
        for j in range(1, NR + 1):
            cand = pm[PRED] + bms[j - 1][PAT]
            win = np.argmin(cand, axis=1)
            cmin = cand[np.arange(NS), win]
            dec[j] = win
            delta[j] = cand - cmin[:, None]
            pm = cmin
    return pm, dec, delta


def decode_float(y, P: Params = Params(), lmax=None, accept_any=False) -> Result:
    NR = P.NR
    L = P.LMAX if lmax is None else lmax
    pm, dec, delta = forward_float(np.asarray(y, dtype=float), P)
    best = int(np.argmin(pm))
    pmin = float(pm[best])
    qc: list = []
    q: list = []

    def insert(cost, cand):
        idx = bisect.bisect_right(qc, cost)
        if idx >= L:
            return
        qc.insert(idx, cost)
        q.insert(idx, cand)
        del qc[L:]
        del q[L:]

    paths, costs = [], []
    for l in range(L):
        if l == 0:
            cost, cand = 0.0, ("end", best)
        else:
            if not q:
                return Result([], True, 0, l, costs)
            cost, cand = qc.pop(0), q.pop(0)
        S = [0] * (NR + 1)
        if cand[0] == "end":
            S[NR] = cand[1]
            jt = NR
        else:
            _, parent, t, x = cand
            S[t:] = paths[parent][t:]
            S[t - 1] = pred(S[t], x)
            jt = t - 1
        for j in range(jt, 0, -1):
            S[j - 1] = pred(S[j], int(dec[j][S[j]]))
        paths.append(S)
        costs.append(cost)
        bits = states_to_bits(S, NR)
        if accept_any or (S[0] == S[NR] and crc_ok(bits, P.CRCW, P.CRC_POLY)):
            return Result(bits[:P.K], False, l + 1, l + 1, costs)
        if l == L - 1:
            break
        if l == 0:
            for s in range(NS):
                if s != best:
                    insert(float(pm[s]) - pmin, ("end", s))
        for j in range(jt, 0, -1):
            d = int(dec[j][S[j]])
            for x in range(4):
                if x != d:
                    insert(cost + float(delta[j][S[j]][x]), ("det", l, j, x))
    return Result([], True, 0, L, costs)
