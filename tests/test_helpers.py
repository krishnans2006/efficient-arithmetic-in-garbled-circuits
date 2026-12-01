import pytest

from helpers import bin_to_hot, half_mul, hot_to_bin, hot_to_word, scale, word_to_hot
from switch_system import Constraint, Evaluator, Wire


def one_hot(position, length, prefix="h"):
    return [
        Wire(f"{prefix}{i}", k=1, value=int(i == position))
        for i in range(length)
    ]


# Exhaust every position and scalar for 1-, 2-, and 3-bit values.
SMALL_INPUTS = [
    (k, position, factor)
    for k in (1, 2, 3)
    for position in range(1 << k)
    for factor in range(1 << k)
]


@pytest.mark.parametrize("k,position,factor", SMALL_INPUTS)
def test_scale(k, position, factor):
    evaluator = Evaluator()
    h = one_hot(position, 1 << k)
    scalar, scaled = scale(evaluator, h, k=k, prefix="scale")
    multiplier = Wire("factor", k=k, value=factor)
    evaluator.add_constraint(Constraint.JOIN, a=scalar, b=multiplier)

    evaluator.solve()

    assert scalar.value == factor
    assert [wire.value for wire in scaled] == [
        factor if i == position else 0 for i in range(len(h))
    ]
    assert scalar.k == k
    assert all(wire.k == k for wire in scaled)


@pytest.mark.parametrize("k,position,factor", SMALL_INPUTS)
def test_half_mul(k, position, factor):
    evaluator = Evaluator()
    h = one_hot(position, 1 << k)
    multiplier = Wire("factor", k=k, value=factor)

    product = half_mul(evaluator, h, multiplier, prefix="mul")
    evaluator.solve()

    assert product.k == k
    assert product.value == (position * factor) % (1 << k)
    assert multiplier.value == factor
    assert [wire.value for wire in h] == [int(i == position) for i in range(len(h))]


def test_scale_waits_for_scalar_input():
    evaluator = Evaluator()
    scalar, scaled = scale(evaluator, one_hot(2, 4), k=9, prefix="scale")
    factor = Wire("factor", k=9)
    evaluator.add_constraint(Constraint.JOIN, a=scalar, b=factor)

    evaluator.solve()
    assert scalar.value is None
    assert [wire.value for wire in scaled] == [0, 0, None, 0]

    factor.set(100)
    evaluator.solve()
    assert scalar.value == 100
    assert [wire.value for wire in scaled] == [0, 0, 100, 0]


def test_half_mul_waits_for_control_values():
    evaluator = Evaluator()
    h = [Wire(f"h{i}", k=1) for i in range(4)]
    product = half_mul(evaluator, h, Wire("factor", k=9, value=100), prefix="mul")

    evaluator.solve()
    assert product.value is None

    for i, wire in enumerate(h):
        wire.set(int(i == 2))
    evaluator.solve()
    assert product.value == 200


def test_half_multipliers_compose_with_deferred_input():
    evaluator = Evaluator()
    factor = Wire("factor", k=4)
    first = half_mul(evaluator, one_hot(2, 4, "a"), factor, prefix="first")
    second = half_mul(evaluator, one_hot(3, 4, "b"), first, prefix="second")

    # Construction adds constraints without evaluating them.
    assert first.value is None
    assert second.value is None
    factor.set(7)
    evaluator.solve()

    assert first.value == 14
    assert second.value == 10  # 3 * 14 modulo 16


def test_scale_mod_div_pipeline():
    evaluator = Evaluator()
    scalar, scaled = scale(evaluator, one_hot(2, 4), k=9, prefix="scale")
    reduced = [Wire(f"modded{i}", k=6) for i in range(4)]
    divided = [Wire(f"divided{i}", k=4) for i in range(4)]
    for source, remainder, quotient in zip(scaled, reduced, divided):
        # Consumers precede their producers to exercise repeated propagation.
        evaluator.add_constraint(Constraint.DIV, a=remainder, output=quotient)
        evaluator.add_constraint(Constraint.MOD, a=source, output=remainder)
    evaluator.add_constraint(Constraint.JOIN, a=scalar, b=Wire("factor", k=9, value=100))

    evaluator.solve()

    assert [wire.value for wire in scaled] == [0, 0, 100, 0]
    assert [wire.value for wire in reduced] == [0, 0, 36, 0]
    assert [wire.value for wire in divided] == [0, 0, 9, 0]


# Include both base cases and all bit patterns through four input bits.
BINARY_INPUTS = [
    (width, value)
    for width in range(1, 5)
    for value in range(1 << width)
]


def binary_bits(value, width):
    """Reference representation, with the most significant bit first."""
    return [int(bit) for bit in format(value, f"0{width}b")]


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_bin_to_hot(width, value):
    evaluator = Evaluator()
    x = [
        Wire(f"x{i}", k=1, value=bit)
        for i, bit in enumerate(binary_bits(value, width))
    ]
    result = bin_to_hot(evaluator, x, prefix="encode")
    evaluator.solve()

    assert [wire.value for wire in result] == [
        int(i == value) for i in range(1 << width)
    ]
    assert all(wire.k == 1 for wire in result)
    assert sum(gate[0] == Constraint.JOIN for gate in evaluator.constraints) == width - 1


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
@pytest.mark.parametrize("wire_width", [1, 5], ids=["bit_entries", "word_entries"])
def test_hot_to_bin(width, value, wire_width):
    evaluator = Evaluator()
    h = [
        Wire(f"h{i}", k=wire_width, value=int(i == value))
        for i in range(1 << width)
    ]
    result = hot_to_bin(evaluator, h, prefix="decode")
    evaluator.solve()

    assert [wire.value for wire in result] == binary_bits(value, width)
    assert all(wire.k == 1 for wire in result)


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_hot_to_word(width, value):
    evaluator = Evaluator()
    h = [
        Wire(f"h{i}", k=width, value=int(i == value))
        for i in range(1 << width)
    ]
    result = hot_to_word(evaluator, h, prefix="decode")
    evaluator.solve()

    assert result.value == value
    assert result.k == width


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_binary_one_hot_round_trip(width, value):
    evaluator = Evaluator()
    # Construct the whole pipeline before assigning any input bits.
    x = [Wire(f"x{i}", k=1) for i in range(width)]
    h = bin_to_hot(evaluator, x, prefix="encode")
    result = hot_to_bin(evaluator, h, prefix="decode")
    for wire, bit in zip(x, binary_bits(value, width)):
        wire.set(bit)
    evaluator.solve()

    assert [wire.value for wire in result] == binary_bits(value, width)


def test_bin_to_hot_resumes_after_input_assignment():
    evaluator = Evaluator()
    x = [Wire(f"x{i}", k=1) for i in range(3)]
    result = bin_to_hot(evaluator, x, prefix="encode")
    evaluator.solve()
    assert all(wire.value is None for wire in result)

    for wire, bit in zip(x, [1, 0, 1]):
        wire.set(bit)
    evaluator.solve()
    assert [wire.value for wire in result] == [0, 0, 0, 0, 0, 1, 0, 0]


@pytest.mark.parametrize("helper", [hot_to_word, hot_to_bin], ids=["word", "binary"])
def test_one_hot_conversion_resumes_after_input_assignment(helper):
    evaluator = Evaluator()
    h = [Wire(f"h{i}", k=3) for i in range(8)]
    result = helper(evaluator, h, prefix="decode")
    outputs = result if isinstance(result, list) else [result]
    evaluator.solve()
    assert all(wire.value is None for wire in outputs)

    for i, wire in enumerate(h):
        wire.set(int(i == 5))
    evaluator.solve()
    expected = [1, 0, 1] if helper is hot_to_bin else [5]
    assert [wire.value for wire in outputs] == expected


WORD_INPUTS = [
    (width, value)
    for width in range(1, 6)
    for value in range(1 << width)
]


@pytest.mark.parametrize("width,value", WORD_INPUTS)
@pytest.mark.parametrize("deferred", [False, True], ids=["known_input", "deferred_input"])
def test_word_to_hot(width, value, deferred):
    evaluator = Evaluator()
    x = Wire("x", k=width, value=None if deferred else value)
    result = word_to_hot(evaluator, x, prefix="encode")

    assert len(result) == 1 << width
    assert all(wire.k == width for wire in result)
    # Gate builders should not evaluate the circuit themselves.
    assert all(wire.value is None for wire in result)

    # One width-k normalization join plus k-1 single-bit joins.
    joined_width = sum(
        gate[1].k for gate in evaluator.constraints if gate[0] == Constraint.JOIN
    )
    assert joined_width == 2 * width - 1

    if deferred:
        evaluator.solve()
        assert all(wire.value is None for wire in result)
        x.set(value)

    evaluator.solve()

    assert [wire.value for wire in result] == [
        int(index == value) for index in range(1 << width)
    ]
    assert x.value == value
    # Check the construction's exact-division guarantee, independently of DIV's shift.
    for gate in evaluator.constraints:
        if gate[0] == Constraint.DIV:
            source, output = gate[1:]
            assert source.value is not None
            assert source.value % (1 << (source.k - output.k)) == 0


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_word_to_hot_round_trips(width, value):
    evaluator = Evaluator()
    x = Wire("x", k=width)
    h = word_to_hot(evaluator, x, prefix="encode")
    recovered_word = hot_to_word(evaluator, h, prefix="word")
    recovered_bits = hot_to_bin(evaluator, h, prefix="binary")
    x.set(value)

    evaluator.solve()

    assert recovered_word.value == value
    assert [wire.value for wire in recovered_bits] == binary_bits(value, width)


@pytest.mark.parametrize(
    "width,value,factor", [(2, 3, 3), (3, 5, 7), (4, 0, 15), (4, 15, 15)]
)
def test_word_to_hot_feeds_half_mul(width, value, factor):
    evaluator = Evaluator()
    x = Wire("x", k=width)
    arithmetic_hot = word_to_hot(evaluator, x, prefix="encode")
    # half_mul uses 1-bit controls; reduce the arithmetic one-hot entries first.
    controls = [Wire(f"control{i}", k=1) for i in range(len(arithmetic_hot))]
    for source, control in zip(arithmetic_hot, controls):
        evaluator.add_constraint(Constraint.MOD, a=source, output=control)
    product = half_mul(
        evaluator, controls, Wire("factor", k=width, value=factor), prefix="multiply"
    )
    x.set(value)

    evaluator.solve()

    assert product.value == (value * factor) % (1 << width)
