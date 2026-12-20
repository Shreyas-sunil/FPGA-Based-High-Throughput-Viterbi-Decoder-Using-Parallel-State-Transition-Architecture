"""Self-checks of the golden model. Run: python3 model/test_golden.py"""
import numpy as np

from slvd_float import decode_float
from slvd_golden import (Params, crc_bits, crc_ok, decode, fwd_cycles, list_cycles, make_frame,
                         tb_encode, worst_case_cycles)


def test_tb_encoder_closes():
    rng = np.random.default_rng(1)
    u = list(rng.integers(0, 2, 64))
    assert len(tb_encode(u)) == 128


def test_crc_roundtrip():
    d = [1, 0, 1, 1, 0, 0, 1, 0] * 8
    assert crc_ok(d + crc_bits(d, 8, 0x145), 8, 0x145)


def test_defaults_dso_crc():
    P = Params()
    assert (P.K, P.N, P.CRC_POLY) == (64, 72, 0x145)


def test_noiseless_rank1():
    P = Params()
    rng = np.random.default_rng(2)
    for _ in range(20):
        data, sym = make_frame(rng, P, None)
        r = decode(sym, P)
        assert not r.erasure and r.rank == 1 and r.data == data


def test_list_costs_nondecreasing():
    P = Params(LMAX=64)
    rng = np.random.default_rng(3)
    seen_list = False
    for _ in range(200):
        data, sym = make_frame(rng, P, 1.0)
        r = decode(sym, P)
        assert all(a <= b for a, b in zip(r.path_costs, r.path_costs[1:]))
        seen_list |= r.rank > 1
    assert seen_list


def test_cycle_model():
    P = Params(LMAX=8)
    rng = np.random.default_rng(4)
    for snr in (None, 4.0, 2.0, 0.0):
        for _ in range(100):
            _, sym = make_frame(rng, P, snr)
            r = decode(sym, P)
            assert r.cycles <= worst_case_cycles(P)
            assert list_cycles(r, P) == r.cycles - fwd_cycles(P)
    _, sym = make_frame(rng, P, None)
    assert decode(sym, P).cycles == fwd_cycles(P) + P.NR + 2   # rank-1 frame


def test_float_reference():
    P = Params()
    rng = np.random.default_rng(5)
    for _ in range(10):
        data, _, y = make_frame(rng, P, None, return_y=True)
        r = decode_float(y, P)
        assert not r.erasure and r.rank == 1 and r.data == data


def test_edge_threshold_off_is_identity():
    rng = np.random.default_rng(6)
    for _ in range(100):
        _, sym = make_frame(rng, Params(), 1.5)
        a, b = decode(sym, Params()), decode(sym, Params(ET=63))
        assert (a.data, a.rank, a.cycles) == (b.data, b.rank, b.cycles)


def test_quantizer_gain():
    from slvd_golden import default_gain, quantize
    # random samples: exact decision thresholds (where floor ties break upward)
    # have probability zero, so q(y) + q(-y) == smax must hold everywhere
    y = np.sort(np.random.default_rng(7).uniform(-3, 3, 5000))
    for sw in (3, 4):
        smax = (1 << sw) - 1
        g = default_gain(sw)
        q = quantize(y, sw, g)
        assert q.min() == 0 and q.max() == smax
        assert np.all(np.diff(q) >= 0)                       # monotone
        assert np.all(q + quantize(-y, sw, g) == smax)       # symmetric mid-rise
        assert quantize(np.array([1.0 / g]), sw, g)[0] == smax
    assert default_gain(3) == Params().GAIN and default_gain(5) == 1.0 and default_gain(3, 0.9) == 0.9


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
