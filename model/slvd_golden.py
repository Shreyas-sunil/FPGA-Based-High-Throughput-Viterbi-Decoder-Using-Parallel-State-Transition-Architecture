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
* Soft input: SW-bit unsigned symbols (front-end gain GAIN, then quantize()),
  0 = confident '0', 2^SW-1 = confident '1'.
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
3. Edge-reduction threshold ET (hardware form of the edge-reduced sectionalized
   trellis of Pi and Zhao, IEEE TBC 2025, DOI 10.1109/TBC.2025.3611594): a detour
   candidate is inserted into the list queue only if its stored delta <= ET.
   ET = 2^DW - 1 (default) disables pruning. The radix-4 trellis used here is a
   sectionalized trellis with section length 2.
4. Cycle model: decode() also returns the exact cycle count that the RTL
   reports on out_cycles (forward + list search, excluding input loading).

Code defaults: k = 64 information bits, 8-bit DSO CRC 0x145 for the
(133, 171) nu=6 TBCC at k=64 (Yang et al., IEEE TIT 2022, Table III), so the
tail-biting block is N = 72 trellis bits (36 radix-4 stages).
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
    N: int = 72          # tail-biting block length (data + CRC bits)
    CRCW: int = 8        # CRC width
    CRC_POLY: int = 0x145  # DSO CRC-8 for nu=6 (133,171) TBCC, k=64 (Yang et al. 2022, Table III)
    IW: int = 2          # wrap-around forward iterations
    LMAX: int = 16       # list cap
    SW: int = 3          # soft symbol width
    GAIN: float = 0.7    # front-end (AGC) gain applied before the SW-bit quantizer
    DW: int = 6          # stored delta width (saturating)
    CW: int = 12         # path cost width (saturating)
    ET: int = -1         # edge-reduction threshold on stored deltas; -1 = 2^DW-1 (off)

    @property
    def ETV(self):
        return (1 << self.DW) - 1 if self.ET < 0 else self.ET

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
    cycles: int = 0      # RTL out_cycles (exact cycle model)
    inserts: int = 0     # queue insertions (activity proxy)
    jts: list = field(default_factory=list)  # traceback depth of each tried path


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


def fwd_cycles(P: Params) -> int:
    """Cycles from the last input beat to the first traceback step:
    IW*NR forward + 1 flush + 6 min-tree + 1 root."""
    return P.IW * P.NR + 8


def decode(sym, P: Params = Params()) -> Result:
    NR = P.NR
    cmax = (1 << P.CW) - 1
    et = P.ETV
    pm, dec, delta = forward(sym, P)
    best = int(np.argmin(pm))
    pmin = int(pm[best])
    cyc = fwd_cycles(P)
    nins = 0
    jts: list = []

    queue_costs: list = []
    queue: list = []

    def insert(cost, cand):
        nonlocal nins
        nins += 1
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
                return Result([], True, 0, l, costs, cyc, nins, jts)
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
        cyc += 1 + jt + 1                      # traceback + check
        jts.append(jt)
        paths.append(S)
        costs.append(cost)
        bits = states_to_bits(S, NR)
        if S[0] == S[NR] and crc_ok(bits, P.CRCW, P.CRC_POLY):
            return Result(bits[:P.K], False, l + 1, l + 1, costs, cyc, nins, jts)
        if l == P.LMAX - 1:
            break
        # lazy expansion of the failed path
        if l == 0:
            cyc += NS
            for s in range(NS):
                if s != best:
                    insert(min(int(pm[s]) - pmin, cmax), ("end", s))
        cyc += 1 + 4 * jt + 1                  # expansion + pop
        for j in range(jt, 0, -1):
            d = int(dec[j][S[j]])
            for x in range(4):
                if x != d and int(delta[j][S[j]][x]) <= et:
                    insert(min(cost + int(delta[j][S[j]][x]), cmax), ("det", l, j, x))
    return Result([], True, 0, P.LMAX, costs, cyc, nins, jts)


def list_cycles(r: Result, P: Params, ins_ports: int = 1) -> int:
    """List-search cycles of a decoded frame (out_cycles minus fwd_cycles)
    for a list engine with ins_ports queue insert ports. ins_ports=1 is the
    current RTL (4 cycles per expanded stage, NS cycles of root expansion);
    ins_ports=p>1 models p parallel inserts: ceil(3/p) cycles per stage and
    ceil((NS-1)/p) cycles of root expansion (architecture option, not in RTL).
    Reproduces r.cycles - fwd_cycles(P) exactly for ins_ports=1."""
    per_stage = 4 if ins_ports == 1 else -(-3 // ins_ports)
    root = NS if ins_ports == 1 else -(-(NS - 1) // ins_ports)
    c = 0
    n = len(r.jts)
    for i, jt in enumerate(r.jts):
        c += 1 + jt + 1
        last = (i == n - 1)
        if last and (not r.erasure or n == P.LMAX):
            break                       # accepted, or erasure at the list cap
        if i == 0:
            c += root
        c += 1 + per_stage * jt + 1
    return c


def worst_case_cycles(P: Params) -> int:
    """Upper bound on out_cycles for list cap LMAX: every path fails and every
    traceback/expansion spans all NR stages (end-state alternatives do)."""
    NR = P.NR
    c = fwd_cycles(P)
    c += (1 + NR + 1)                          # root traceback + check
    if P.LMAX == 1:
        return c
    c += NS + (1 + 4 * NR + 1)                 # root expansion + pop
    for l in range(1, P.LMAX):
        c += 1 + NR + 1                        # traceback (jt <= NR) + check
        if l < P.LMAX - 1:
            c += 1 + 4 * NR + 1                # expansion + pop
    return c


# ----------------------------------------------------------------- channel
def quantize(y, sw: int, gain: float = 1.0):
    """Uniform SW-bit mid-rise quantiser of BPSK samples (bit 1 -> +1) after a
    front-end gain: levels 0..2^SW-1, clipping at |gain*y| = 1 - 1/(2^SW-1).
    gain < 1 widens the clipping range relative to the noise; gain = 0.7 for
    SW=3 and 0.5 for SW=4 minimise the FER at Eb/N0 = 3 dB (results/README.md)."""
    smax = (1 << sw) - 1
    q = np.floor((gain * np.asarray(y) + 1.0) * (smax / 2.0) + 0.5)
    return np.clip(q, 0, smax).astype(np.int64)


DEFAULT_GAIN = {3: 0.7, 4: 0.5}


def default_gain(sw: int, gain=None) -> float:
    """Front-end gain: the explicit value if given, else the FER-optimised
    gain for this soft width at Eb/N0 = 3 dB (1.0 for untuned widths)."""
    return float(gain) if gain is not None else DEFAULT_GAIN.get(sw, 1.0)


def make_frame(rng, P: Params, ebn0_db=None, return_y=False):
    """Random CRC-TBCC frame. ebn0_db=None gives noiseless hard symbols.
    With return_y=True also returns the unquantized channel samples."""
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
    if return_y:
        return data, quantize(y, P.SW, P.GAIN), y
    return data, quantize(y, P.SW, P.GAIN)
