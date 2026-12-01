"""Short arithmetic contracts; missing operations are explicitly skipped."""

from itertools import product
from types import SimpleNamespace

import pytest

import shorts
from switch_system import Constraint, Evaluator, Wire


BINARY_OPS = [
    ("short_add", lambda a, b: a + b),
    ("short_subtract", lambda a, b: a - b),
    ("short_mul", lambda a, b: a * b),
]
PAIRS = [
    (k, a, b)
    for k in range(1, 4)
    for a in range(1 << k)
    for b in range(1 << k)
]


def operation(name):
    implementation = getattr(shorts, name, None)
    if implementation is None:
        pytest.skip(f"{name} is not implemented yet")
    return implementation


def digits(value, k):
    return [int(bit) for bit in format(value, f"0{k}b")]


def short_input(prefix, k, mask):
    """Build independent, initially unknown input encodings."""
    return shorts.Short(
        [Wire(f"{prefix}.h{i}", k) for i in range(1 << k)],
        Wire(f"{prefix}.alpha", k, mask),
        [Wire(f"{prefix}.alpha{i}", 1, bit)
         for i, bit in enumerate(digits(mask, k))],
    )


def assign_short(source, value):
    position = (value + source.a.value) % (1 << source.a.k)
    for i, wire in enumerate(source.H):
        wire.set(int(i == position))


def output_mask(monkeypatch, k, mask):
    bits = iter(digits(mask, k))

    def randbits(width):
        if width == k:
            return mask
        assert width == 1
        return next(bits)

    monkeypatch.setattr(shorts, "secrets", SimpleNamespace(randbits=randbits))


def assert_short(result, value, k, mask):
    assert isinstance(result, shorts.Short)
    assert result.a.k == k
    assert result.a.value == mask
    assert len(result.a_bits) == k
    assert all(wire.k == 1 for wire in result.a_bits)
    assert [wire.value for wire in result.a_bits] == digits(mask, k)
    assert len(result.H) == 1 << k
    assert all(wire.k == k for wire in result.H)
    position = (value + mask) % (1 << k)
    assert [wire.value for wire in result.H] == [
        int(i == position) for i in range(1 << k)
    ]


def join_width(evaluator):
    return sum(gate[1].k for gate in evaluator.constraints
               if gate[0] == Constraint.JOIN)


def check_binary(monkeypatch, name, evaluate, k, a, b, alpha, beta, gamma):
    build = operation(name)
    output_mask(monkeypatch, k, gamma)
    evaluator = Evaluator()
    left = short_input("left", k, alpha)
    right = short_input("right", k, beta)
    result = build(evaluator, left, right, "operation")
    decoded = shorts.short_to_word(evaluator, result, "decode")

    # Operations must build circuits before operand values are available.
    evaluator.solve()
    assert decoded.value is None
    assign_short(left, a)
    assign_short(right, b)
    evaluator.solve()

    expected = evaluate(a, b) % (1 << k)
    assert_short(result, expected, k, gamma)
    assert decoded.k == k
    assert decoded.value == expected
    assert_short(left, a, k, alpha)
    assert_short(right, b, k, beta)
    # Only the operation's constraints are counted; inputs were made directly.
    assert join_width(evaluator) == (4 * k - 1 if name == "short_mul" else 2 * k - 1)


@pytest.mark.parametrize("name,evaluate", BINARY_OPS, ids=[op[0] for op in BINARY_OPS])
@pytest.mark.parametrize("k,a,b", PAIRS)
def test_binary_short_operations(name, evaluate, k, a, b, monkeypatch):
    check_binary(monkeypatch, name, evaluate, k, a, b,
                 alpha=(1 << k) - 1, beta=1, gamma=a ^ b)


@pytest.mark.parametrize("name,evaluate", BINARY_OPS, ids=[op[0] for op in BINARY_OPS])
@pytest.mark.parametrize("alpha,beta,gamma", list(product(range(4), repeat=3)))
def test_binary_operations_with_all_two_bit_masks(name, evaluate, alpha, beta, gamma, monkeypatch):
    check_binary(monkeypatch, name, evaluate, 2, 1, 3, alpha, beta, gamma)


@pytest.mark.parametrize("k,value", [(k, v) for k in range(1, 4) for v in range(1 << k)])
@pytest.mark.parametrize("factor", [-3, -1, 0, 1, 2, 3, 17])
def test_public_scaling(k, value, factor, monkeypatch):
    build = operation("short_scale")
    mask = (1 << k) - 1
    output_mask(monkeypatch, k, mask)
    evaluator = Evaluator()
    source = short_input("input", k, 1)
    result = build(evaluator, source, factor, "scale")
    decoded = shorts.short_to_word(evaluator, result, "decode")
    assign_short(source, value)
    evaluator.solve()

    expected = value * factor % (1 << k)
    assert_short(result, expected, k, mask)
    assert decoded.value == expected
    assert join_width(evaluator) == 2 * k - 1


@pytest.mark.parametrize("name,evaluate", BINARY_OPS, ids=[op[0] for op in BINARY_OPS])
def test_same_short_as_both_operands(name, evaluate, monkeypatch):
    build = operation(name)
    output_mask(monkeypatch, 3, 2)
    evaluator = Evaluator()
    source = short_input("input", 3, 5)
    result = build(evaluator, source, source, "same")
    assign_short(source, 7)
    evaluator.solve()
    assert_short(result, evaluate(7, 7) % 8, 3, 2)


@pytest.mark.parametrize("name", [op[0] for op in BINARY_OPS])
@pytest.mark.parametrize("widths", [(2, 3), (3, 2)])
def test_mismatched_short_widths(name, widths):
    build = operation(name)
    evaluator = Evaluator()
    left = short_input("left", widths[0], 0)
    right = short_input("right", widths[1], 0)
    with pytest.raises(ValueError, match="matching widths"):
        build(evaluator, left, right, "invalid")
    assert not evaluator.constraints


def test_chained_additions_sample_separate_masks(monkeypatch):
    build = operation("short_add")
    # The two results use masks 2 and 5, sampled as MSB-first bits.
    masks = iter(digits(2, 3) + digits(5, 3))

    def randbits(width):
        assert width == 1
        return next(masks)

    monkeypatch.setattr(shorts, "secrets", SimpleNamespace(randbits=randbits))
    evaluator = Evaluator()
    a, b, c = [short_input(name, 3, mask)
               for name, mask in [("a", 1), ("b", 3), ("c", 6)]]
    first = build(evaluator, a, b, "first")
    second = build(evaluator, first, c, "second")
    decoded = shorts.short_to_word(evaluator, second, "decode")
    for source, value in [(a, 7), (b, 3), (c, 5)]:
        assign_short(source, value)
    evaluator.solve()

    assert_short(first, 2, 3, 2)
    assert_short(second, 7, 3, 5)
    assert decoded.value == 7
    assert join_width(evaluator) == 2 * (2 * 3 - 1)
