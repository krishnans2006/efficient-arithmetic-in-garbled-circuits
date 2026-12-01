"""Short conversion contracts: MSB-first bits and arithmetic one-hot wires."""

from itertools import cycle
from types import SimpleNamespace

import pytest

from switch_system import Evaluator, Wire
from shorts import (
    Short,
    bin_to_short,
    short_to_bin,
    short_to_word,
    word_to_short,
)


SMALL_INPUTS = [
    (k, value, mask)
    for k in range(1, 5)
    for value in range(1 << k)
    for mask in range(1 << k)
]
WORDS = [(k, value) for k in range(1, 5) for value in range(1 << k)]


def binary_digits(value, k):
    return [int(bit) for bit in format(value, f"0{k}b")]


def assign_bits(wires, value):
    for wire, bit in zip(wires, binary_digits(value, len(wires))):
        wire.set(bit)


def assert_binary(wires, value, k):
    assert len(wires) == k
    assert all(wire.k == 1 for wire in wires)
    assert [wire.value for wire in wires] == binary_digits(value, k)


def fix_short_mask(monkeypatch, mask, k):
    """Allow sampling the mask either as one word or as MSB-first bits."""
    digits = iter(binary_digits(mask, k))

    def randbits(width):
        if width == k:
            return mask
        assert width == 1
        return next(digits)

    # Replace this module's binding, not the shared secrets module: Boolean
    # gates sample independent Beaver masks while building these conversions.
    monkeypatch.setattr("shorts.secrets", SimpleNamespace(randbits=randbits))


@pytest.fixture(autouse=True)
def deterministic_boolean_masks(monkeypatch):
    masks = cycle((0, 1, 1, 0))

    def randbits(width):
        assert width == 1
        return next(masks)

    monkeypatch.setattr("boolean.secrets", SimpleNamespace(randbits=randbits))


@pytest.mark.parametrize("k,value,mask", SMALL_INPUTS)
def test_short_to_bin(k, value, mask):
    evaluator = Evaluator()
    # Construct the input independently of bin_to_short/word_to_short so a
    # shared conversion bug cannot make this test pass by cancellation.
    hot = [Wire(f"h{i}", k=k) for i in range(1 << k)]
    alpha = Wire("alpha", k=k, value=mask)
    alpha_bits = [
        Wire(f"alpha_bit{i}", k=1, value=bit)
        for i, bit in enumerate(binary_digits(mask, k))
    ]
    source = Short(hot, alpha, alpha_bits)
    output = short_to_bin(evaluator, source, "decode")

    assert len(output) == k
    assert all(wire.k == 1 for wire in output)
    evaluator.solve()
    assert all(wire.value is None for wire in output)

    position = (value + mask) % (1 << k)
    for i, wire in enumerate(hot):
        wire.set(int(i == position))
    evaluator.solve()

    assert_binary(output, value, k)
    assert source.a.value == mask


@pytest.mark.parametrize("k,value,mask", SMALL_INPUTS)
def test_bin_to_short(k, value, mask, monkeypatch):
    fix_short_mask(monkeypatch, mask, k)
    evaluator = Evaluator()
    source = [Wire(f"x{i}", k=1) for i in range(k)]
    output = bin_to_short(evaluator, source, "encode")

    assert isinstance(output, Short)
    assert output.a.k == k
    assert output.a.value == mask
    assert_binary(output.a_bits, mask, k)
    assert len(output.H) == 1 << k
    # The existing Short/short_to_word interface uses arithmetic one-hot
    # entries in Z_(2**k), including when constructed from bit wires.
    assert all(wire.k == k for wire in output.H)
    evaluator.solve()
    assert any(wire.value is None for wire in output.H)

    assign_bits(source, value)
    evaluator.solve()

    position = (value + mask) % (1 << k)
    assert [wire.value for wire in output.H] == [
        int(i == position) for i in range(1 << k)
    ]
    assert_binary(source, value, k)


@pytest.mark.parametrize("k,value", WORDS)
def test_binary_short_round_trip(k, value, monkeypatch):
    # A mask of all ones exercises modular wraparound and borrow propagation.
    fix_short_mask(monkeypatch, (1 << k) - 1, k)
    evaluator = Evaluator()
    source = [Wire(f"x{i}", k=1) for i in range(k)]
    encoded = bin_to_short(evaluator, source, "encode")
    decoded_bits = short_to_bin(evaluator, encoded, "decode_bits")
    decoded_word = short_to_word(evaluator, encoded, "decode_word")

    assign_bits(source, value)
    evaluator.solve()

    assert_binary(decoded_bits, value, k)
    assert decoded_word.k == k
    assert decoded_word.value == value


@pytest.mark.parametrize("k,value", WORDS)
def test_word_to_short_to_bin(k, value, monkeypatch):
    fix_short_mask(monkeypatch, (1 << k) - 1, k)
    evaluator = Evaluator()
    source = Wire("x", k=k)
    encoded = word_to_short(evaluator, source, "encode")
    assert encoded.a.k == k
    assert encoded.a.value == (1 << k) - 1
    assert_binary(encoded.a_bits, encoded.a.value, k)
    output = short_to_bin(evaluator, encoded, "decode")

    source.set(value)
    evaluator.solve()

    assert_binary(output, value, k)
