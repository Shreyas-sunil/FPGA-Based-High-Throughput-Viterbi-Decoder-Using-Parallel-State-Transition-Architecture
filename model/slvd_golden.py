"""Bit-true golden model of the parallel-state-transition serial list Viterbi
decoder (PST-SLVD) for CRC-aided tail-biting convolutional codes (CRC-TBCC).

The model mirrors the RTL in ../rtl exactly (fixed-point widths, tie-breaking,
saturation and the order in which list candidates are inserted), so that RTL
outputs can be compared bit for bit.

Conventions
-----------
* Code: rate 1/2, K=7 (m=6, 64 states), generators 171/133 (octal).
* Encoder register: bit 6 = current input u_t, bits 5..0 = u_{t-1}..u_{t-6}.
  State s = bits 5..0. Next state = (u << 5) | (s >> 1).
* Tail-biting: initial state = state after the last 6 information bits.
* Radix-4 (two-stage look-ahead) trellis: one radix-4 stage j (1..NR) consumes
  inputs u_{2j-2}, u_{2j-1} and four coded symbols
  c1(u_{2j-2}), c2(u_{2j-2}), c1(u_{2j-1}), c2(u_{2j-1}).
  Predecessor x (0..3) of state s is ((s << 2) & 63) | x.
* Soft input: SW-bit unsigned symbols, 0 = confident '0', 2^SW-1 = confident '1'.
  Branch metric (distance, smaller is better): r if expected 0, (2^SW-1)-r if 1.
* CRC: non-reflected, init 0, CRC bits appended MSB first after the K data bits.

Decoding algorithm
------------------
1. Forward pass: IW wrap-around iterations (WAVA-style initialisation) of a
   64-state radix-4 add-compare-select array. In the last iteration every node
   stores the survivor decision and the 4 candidate-minus-survivor metric
   differences (saturated to DW bits).
2. Serial list search (tree-trellis / Seshadri-Sundberg style): every path is
   (end state, set of detours). Path cost = end-metric gap + sum of detour
   deltas. Paths are produced best first from a bounded sorted candidate
   queue of LMAX entries. The l-th path is accepted when it is tail-biting
   (start state == end state) and the CRC passes. Children of a path are only
   generated when the path fails (lazy expansion), so rank-1 frames cost one
   traceback. After LMAX rejected paths the frame is declared an erasure.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field

import numpy as np

M = 6
NS = 1 << M
G = (0o171, 0o133)


def parity(x: int) -> int:
    return bin(x).count("1") & 1


def step(s: int, u: int):
    reg = (u << 6) | s
    return (u << 5) | (s >> 1), (parity(reg & G[0]), parity(reg & G[1]))


def pred(s: int, x: int) -> int:
    return ((s << 2) & (NS - 1)) | x


def r4_pattern(s2: int, x: int) -> int:
    """4-bit expected coded pattern for radix-4 branch pred(s2,x) -> s2.
    Bit 3 = c1(u0), bit 2 = c2(u0), bit 1 = c1(u1), bit 0 = c2(u1)."""
    sp = pred(s2, x)
    u0 = (s2 >> 4) & 1
    u1 = (s2 >> 5) & 1
    s1, (a, b) = step(sp, u0)
    s2b, (c, d) = step(s1, u1)
    assert s2b == s2
    return (a << 3) | (b << 2) | (c << 1) | d


PAT = np.array([[r4_pattern(s, x) for x in range(4)] for s in range(NS)], dtype=np.int64)
PRED = np.array([[pred(s, x) for x in range(4)] for s in range(NS)], dtype=np.int64)


def tb_encode(u):
    """Tail-biting encode of bit list u (len N). Returns 2N coded bits."""
    n = len(u)
    s = 0
    for i in range(M):
        s |= u[n - 1 - i] << (M - 1 - i)
    out = []
    for b in u:
        s, (c1, c2) = step(s, b)
        out += [c1, c2]
    return out


def crc_bits(data, crcw: int, poly: int):
    """poly includes the x^crcw term (e.g. 0x107 for x^8+x^2+x+1)."""
    mask = (1 << crcw) - 1
    reg = 0
    for b in data:
        fb = ((reg >> (crcw - 1)) & 1) ^ b
        reg = (reg << 1) & mask
        if fb:
            reg ^= poly & mask
    return [(reg >> (crcw - 1 - i)) & 1 for i in range(crcw)]


def crc_ok(bits, crcw: int, poly: int) -> bool:
    k = len(bits) - crcw
    return crc_bits(bits[:k], crcw, poly) == list(bits[k:])


@dataclass
class Params:
    N: int = 64          # tail-biting block length (data + CRC bits)
    CRCW: int = 8        # CRC width
    CRC_POLY: int = 0x107  # placeholder CRC-8; replace with a DSO CRC from Yang et al. [verify]
    IW: int = 2          # wrap-around forward iterations
    LMAX: int = 16       # list cap
    SW: int = 3          # soft symbol width
    DW: int = 6          # stored delta width (saturating)
    CW: int = 12         # path cost width (saturating)

    @property
    def NR(self):
        return self.N // 2

    @property
    def K(self):
        return self.N - self.CRCW


@dataclass
class Result:
    data: list
    erasure: bool
    rank: int            # 1-based list rank of the accepted path, 0 on erasure
    paths_tried: int
    path_costs: list = field(default_factory=list)


def bm4_table(sym4, sw: int):
    """16 radix-4 branch metrics for one stage. sym4 = 4 soft symbols."""
    smax = (1 << sw) - 1
    bm = np.zeros(16, dtype=np.int64)
    for p in range(16):
        acc = 0
        for i in range(4):
            e = (p >> (3 - i)) & 1
            acc += (smax - sym4[i]) if e else sym4[i]
        bm[p] = acc
    return bm


def forward(sym, P: Params):
    """sym: 2N soft symbols. Returns (pm, dec[NR+1,64], delta[NR+1,64,4])."""
    NR = P.NR
    dmax = (1 << P.DW) - 1
    pm = np.zeros(NS, dtype=np.int64)
    dec = np.zeros((NR + 1, NS), dtype=np.int64)
    delta = np.zeros((NR + 1, NS, 4), dtype=np.int64)
    bms = [bm4_table(sym[4 * (j - 1):4 * j], P.SW) for j in range(1, NR + 1)]
    for _ in range(P.IW):
        for j in range(1, NR + 1):
            cand = pm[PRED] + bms[j - 1][PAT]           # (64, 4)
            win = np.argmin(cand, axis=1)                # first index on ties
            cmin = cand[np.arange(NS), win]
            dec[j] = win
            delta[j] = np.minimum(cand - cmin[:, None], dmax)
            pm = cmin
    return pm, dec, delta


def states_to_bits(S, NR):
    u = []
    for j in range(1, NR + 1):
        u += [(S[j] >> 4) & 1, (S[j] >> 5) & 1]
    return u


def decode(sym, P: Params = Params()) -> Result:
    NR = P.NR
    cmax = (1 << P.CW) - 1
    pm, dec, delta = forward(sym, P)
    best = int(np.argmin(pm))
    pmin = int(pm[best])

    queue_costs: list = []
    queue: list = []

    def insert(cost, cand):
        idx = bisect.bisect_right(queue_costs, cost)
        if idx >= P.LMAX:
            return
        queue_costs.insert(idx, cost)
        queue.insert(idx, cand)
        del queue_costs[P.LMAX:]
        del queue[P.LMAX:]

    paths = []
    costs = []
    for l in range(P.LMAX):
        if l == 0:
            cost, cand = 0, ("end", best)
        else:
            if not queue:
                return Result([], True, 0, l, costs)
            cost, cand = queue_costs.pop(0), queue.pop(0)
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
        if S[0] == S[NR] and crc_ok(bits, P.CRCW, P.CRC_POLY):
            return Result(bits[:P.K], False, l + 1, l + 1, costs)
        if l == P.LMAX - 1:
            break
        # lazy expansion of the failed path
        if l == 0:
            for s in range(NS):
                if s != best:
                    insert(min(int(pm[s]) - pmin, cmax), ("end", s))
        for j in range(jt, 0, -1):
            d = int(dec[j][S[j]])
            for x in range(4):
                if x != d:
                    insert(min(cost + int(delta[j][S[j]][x]), cmax), ("det", l, j, x))
    return Result([], True, 0, P.LMAX, costs)


# ----------------------------------------------------------------- channel
def quantize(y, sw: int):
    """Uniform SW-bit quantiser of BPSK samples (bit 1 -> +1)."""
    smax = (1 << sw) - 1
    q = np.floor((y + 1.0) * (smax / 2.0) + 0.5)
    return np.clip(q, 0, smax).astype(np.int64)


def make_frame(rng, P: Params, ebn0_db=None):
    """Random CRC-TBCC frame. ebn0_db=None gives noiseless hard symbols."""
    data = list(rng.integers(0, 2, P.K))
    u = data + crc_bits(data, P.CRCW, P.CRC_POLY)
    c = np.array(tb_encode(u))
    x = 2.0 * c - 1.0
    if ebn0_db is None:
        y = x
    else:
        rate = P.K / (2 * P.N)
        sigma = np.sqrt(1.0 / (2 * rate * 10 ** (ebn0_db / 10)))
        y = x + sigma * rng.standard_normal(len(x))
    return data, quantize(y, P.SW)
