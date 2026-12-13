"""Self-checks of the golden model. Run: python3 model/test_golden.py"""
import numpy as np

from slvd_golden import Params, crc_bits, crc_ok, decode, make_frame, tb_encode


def test_tb_encoder_closes():
    rng = np.random.default_rng(1)
    u = list(rng.integers(0, 2, 64))
    assert len(tb_encode(u)) == 128


def test_crc_roundtrip():
    d = [1, 0, 1, 1, 0, 0, 1, 0] * 7
    assert crc_ok(d + crc_bits(d, 8, 0x107), 8, 0x107)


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


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
