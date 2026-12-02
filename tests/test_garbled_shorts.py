from itertools import product
from operator import add, mul, sub

import pytest
from garbled_session import run_session

from short_circuits import build_short_circuit


@pytest.mark.parametrize("name,oracle", [("add", add), ("subtract", sub), ("multiply", mul)])
@pytest.mark.parametrize("x,y", list(product(range(4), repeat=2)))
def test_two_bit_short_arithmetic(name, oracle, x, y):
    circuit, garbler = build_short_circuit(name, 2)
    garbler["y"] = y
    assert run_session(circuit, garbler, {"x": x}) == {"result.out": oracle(x, y) % 4}


@pytest.mark.parametrize("x,factor", list(product(range(4), [-1, 0, 1, 2, 3])))
def test_two_bit_short_scale(x, factor):
    circuit, garbler = build_short_circuit("scale", 2, factor=factor)
    assert run_session(circuit, garbler, {"x": x}) == {"result.out": (x * factor) % 4}


@pytest.mark.parametrize("k,x,y", [(1, 1, 1), (3, 7, 7), (4, 15, 11)])
def test_garbled_product_at_other_widths(k, x, y):
    circuit, garbler = build_short_circuit("multiply", k)
    assert all("value" not in wire for wire in circuit["wires"])
    garbler["y"] = y
    assert run_session(circuit, garbler, {"x": x}) == {"result.out": (x * y) % (1 << k)}


def test_public_multiplication_circuit_is_independent_of_private_masks(monkeypatch):
    from types import SimpleNamespace

    import shorts

    def build_with_mask_bit(bit):
        monkeypatch.setattr(shorts, "secrets", SimpleNamespace(randbits=lambda width: bit))
        return build_short_circuit("multiply", 2)

    zero_circuit, zero_inputs = build_with_mask_bit(0)
    ones_circuit, ones_inputs = build_with_mask_bit(1)
    assert zero_circuit == ones_circuit
    assert zero_inputs["op.ab"] == 0
    assert ones_inputs["op.ab"] == 1  # 3 * 3 mod 4
