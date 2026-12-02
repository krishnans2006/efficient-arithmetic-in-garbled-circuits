from itertools import product

import pytest

from boolean import (
    binary_add,
    binary_subtract,
    create_and,
    create_not,
    create_oblivious_and,
    create_xor,
)
from switch_system import Constraint, Evaluator, Wire


def bits(name, width):
    return [Wire(f"{name}{i}", k=1) for i in range(width)]


def assign(wires, value):
    for wire, bit in zip(wires, format(value, f"0{len(wires)}b")):
        wire.set(int(bit))


@pytest.fixture(autouse=True)
def deterministic_masks(monkeypatch):
    # Every test is repeatable; the separate AND test enumerates all mask pairs.
    monkeypatch.setattr("boolean.secrets.randbits", lambda width: 0)


@pytest.mark.parametrize("a,b,alpha,beta", list(product(range(2), repeat=4)))
def test_masked_and(a, b, alpha, beta, monkeypatch):
    masks = iter((alpha, beta))
    monkeypatch.setattr("boolean.secrets.randbits", lambda width: next(masks))
    evaluator = Evaluator()
    left, right = Wire("a", 1), Wire("b", 1)
    output = create_oblivious_and(evaluator, left, right, "and")
    left.set(a)
    right.set(b)
    evaluator.solve()
    assert output.value == (a & b)
    assert sum(g[1].k for g in evaluator.constraints if g[0] == Constraint.JOIN) == 2


@pytest.mark.parametrize("a,b", list(product(range(2), repeat=2)))
def test_xor_and_not(a, b):
    evaluator = Evaluator()
    left, right = Wire("a", 1, a), Wire("b", 1, b)
    xor = create_xor(evaluator, [left, right], "xor")
    inverted = create_not(evaluator, left, "not")
    evaluator.solve()
    assert xor.value == (a ^ b)
    assert inverted.value == 1 - a


@pytest.mark.parametrize("a,b", list(product(range(2), repeat=2)))
def test_non_oblivious_and(a, b):
    evaluator = Evaluator()
    left, right = Wire("a", 1), Wire("b", 1)
    output = create_and(evaluator, left, right, "and")
    left.set(a)
    right.set(b)
    evaluator.solve()
    assert output.value == (a & b)


@pytest.mark.parametrize("values", list(product(range(2), repeat=3)))
def test_xor_multiple_inputs(values):
    evaluator = Evaluator()
    inputs = bits("x", len(values))
    output = create_xor(evaluator, inputs, "xor")
    for wire, value in zip(inputs, values):
        wire.set(value)
    evaluator.solve()
    assert output.value == sum(values) % 2


def test_xor_cancels_unknown_repeated_wire():
    evaluator = Evaluator()
    unknown = Wire("unknown", 1)
    known = Wire("known", 1, 1)
    output = create_xor(evaluator, [unknown, known, unknown], "xor")
    evaluator.solve()
    assert output.value == 1
    assert unknown.value is None


INPUTS = [(k, a, b) for k in range(1, 5) for a in range(1 << k) for b in range(1 << k)]


@pytest.mark.parametrize("operation", [binary_add, binary_subtract], ids=["add", "subtract"])
@pytest.mark.parametrize("width,a,b", INPUTS)
def test_binary_arithmetic(operation, width, a, b):
    evaluator = Evaluator()
    left, right = bits("a", width), bits("b", width)
    output = operation(evaluator, left, right, "arithmetic")
    assert len(output) == width
    assert all(w.k == 1 and w.value is None for w in output)
    assign(left, a)
    assign(right, b)
    evaluator.solve()
    expected = (a + b if operation is binary_add else a - b) % (1 << width)
    assert [w.value for w in output] == [int(bit) for bit in format(expected, f"0{width}b")]
    assert sum(g[1].k for g in evaluator.constraints if g[0] == Constraint.JOIN) == 2 * (width - 1)


@pytest.mark.parametrize("operation", [binary_add, binary_subtract])
@pytest.mark.parametrize("mask_pair", list(product(range(2), repeat=2)))
def test_long_carry_and_borrow_chains(operation, mask_pair, monkeypatch):
    from itertools import cycle

    masks = cycle(mask_pair)
    monkeypatch.setattr("boolean.secrets.randbits", lambda width: next(masks))
    evaluator = Evaluator()
    left, right = bits("a", 16), bits("b", 16)
    output = operation(evaluator, left, right, "arithmetic")
    evaluator.solve()
    assert output[0].value is None
    assign(left, 65535 if operation is binary_add else 0)
    assign(right, 1)
    evaluator.solve()
    assert [w.value for w in output] == [0 if operation is binary_add else 1] * 16


@pytest.mark.parametrize("operation", [binary_add, binary_subtract])
def test_shared_operand_wires(operation):
    evaluator = Evaluator()
    operand = bits("a", 4)
    output = operation(evaluator, operand, operand, "same")
    assign(operand, 7)
    evaluator.solve()
    assert [w.value for w in output] == ([1, 1, 1, 0] if operation is binary_add else [0, 0, 0, 0])


@pytest.mark.parametrize("operation", [binary_add, binary_subtract])
@pytest.mark.parametrize("invalid", ["length", "width"])
def test_invalid_operands(operation, invalid):
    evaluator = Evaluator()
    left, right = bits("a", 2), bits("b", 2)
    if invalid == "length":
        right.pop()
    else:
        right[0] = Wire("wide", 2)
    with pytest.raises(ValueError):
        operation(evaluator, left, right, "invalid")
    assert not evaluator.constraints


def test_empty_add():
    evaluator = Evaluator()
    assert binary_add(evaluator, [], [], "empty") == []
    assert not evaluator.constraints
