import pytest

from src.helpers import bin_to_hot, half_mul, hot_to_bin, hot_to_word, scale, word_to_hot
from src.main import Constraint, Solver, Wire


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
    solver = Solver()
    h = one_hot(position, 1 << k)
    scalar, scaled = scale(solver, h, k=k, prefix="scale")
    multiplier = Wire("factor", k=k, value=factor)
    solver.add_constraint(Constraint.JOIN, a=scalar, b=multiplier)

    solver.solve()

    assert scalar.value == factor
    assert [wire.value for wire in scaled] == [
        factor if i == position else 0 for i in range(len(h))
    ]
    assert scalar.k == k
    assert all(wire.k == k for wire in scaled)


@pytest.mark.parametrize("k,position,factor", SMALL_INPUTS)
def test_half_mul(k, position, factor):
    solver = Solver()
    h = one_hot(position, 1 << k)
    multiplier = Wire("factor", k=k, value=factor)

    product = half_mul(solver, h, multiplier, prefix="mul")
    solver.solve()

    assert product.k == k
    assert product.value == (position * factor) % (1 << k)
    assert multiplier.value == factor
    assert [wire.value for wire in h] == [int(i == position) for i in range(len(h))]


def test_scale_waits_for_scalar_input():
    solver = Solver()
    scalar, scaled = scale(solver, one_hot(2, 4), k=9, prefix="scale")
    factor = Wire("factor", k=9)
    solver.add_constraint(Constraint.JOIN, a=scalar, b=factor)

    solver.solve()
    assert scalar.value is None
    assert [wire.value for wire in scaled] == [0, 0, None, 0]

    factor.set(100)
    solver.solve()
    assert scalar.value == 100
    assert [wire.value for wire in scaled] == [0, 0, 100, 0]


def test_half_mul_waits_for_control_values():
    solver = Solver()
    h = [Wire(f"h{i}", k=1) for i in range(4)]
    product = half_mul(solver, h, Wire("factor", k=9, value=100), prefix="mul")

    solver.solve()
    assert product.value is None

    for i, wire in enumerate(h):
        wire.set(int(i == 2))
    solver.solve()
    assert product.value == 200


def test_half_multipliers_compose_with_deferred_input():
    solver = Solver()
    factor = Wire("factor", k=4)
    first = half_mul(solver, one_hot(2, 4, "a"), factor, prefix="first")
    second = half_mul(solver, one_hot(3, 4, "b"), first, prefix="second")

    # Construction adds constraints without evaluating them.
    assert first.value is None
    assert second.value is None
    factor.set(7)
    solver.solve()

    assert first.value == 14
    assert second.value == 10  # 3 * 14 modulo 16


def test_scale_mod_div_pipeline():
    solver = Solver()
    scalar, scaled = scale(solver, one_hot(2, 4), k=9, prefix="scale")
    reduced = [Wire(f"modded{i}", k=6) for i in range(4)]
    divided = [Wire(f"divided{i}", k=4) for i in range(4)]
    for source, remainder, quotient in zip(scaled, reduced, divided):
        # Consumers precede their producers to exercise repeated propagation.
        solver.add_constraint(Constraint.DIV, a=remainder, output=quotient)
        solver.add_constraint(Constraint.MOD, a=source, output=remainder)
    solver.add_constraint(Constraint.JOIN, a=scalar, b=Wire("factor", k=9, value=100))

    solver.solve()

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
    solver = Solver()
    x = [
        Wire(f"x{i}", k=1, value=bit)
        for i, bit in enumerate(binary_bits(value, width))
    ]
    result = bin_to_hot(solver, x, prefix="encode")
    solver.solve()

    assert [wire.value for wire in result] == [
        int(i == value) for i in range(1 << width)
    ]
    assert all(wire.k == 1 for wire in result)
    assert sum(gate[0] == Constraint.JOIN for gate in solver.constraints) == width - 1


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
@pytest.mark.parametrize("wire_width", [1, 5], ids=["bit_entries", "word_entries"])
def test_hot_to_bin(width, value, wire_width):
    solver = Solver()
    h = [
        Wire(f"h{i}", k=wire_width, value=int(i == value))
        for i in range(1 << width)
    ]
    result = hot_to_bin(solver, h, prefix="decode")
    solver.solve()

    assert [wire.value for wire in result] == binary_bits(value, width)
    assert all(wire.k == 1 for wire in result)


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_hot_to_word(width, value):
    solver = Solver()
    h = [
        Wire(f"h{i}", k=width, value=int(i == value))
        for i in range(1 << width)
    ]
    result = hot_to_word(solver, h, prefix="decode")
    solver.solve()

    assert result.value == value
    assert result.k == width


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_binary_one_hot_round_trip(width, value):
    solver = Solver()
    # Construct the whole pipeline before assigning any input bits.
    x = [Wire(f"x{i}", k=1) for i in range(width)]
    h = bin_to_hot(solver, x, prefix="encode")
    result = hot_to_bin(solver, h, prefix="decode")
    for wire, bit in zip(x, binary_bits(value, width)):
        wire.set(bit)
    solver.solve()

    assert [wire.value for wire in result] == binary_bits(value, width)


def test_bin_to_hot_resumes_after_input_assignment():
    solver = Solver()
    x = [Wire(f"x{i}", k=1) for i in range(3)]
    result = bin_to_hot(solver, x, prefix="encode")
    solver.solve()
    assert all(wire.value is None for wire in result)

    for wire, bit in zip(x, [1, 0, 1]):
        wire.set(bit)
    solver.solve()
    assert [wire.value for wire in result] == [0, 0, 0, 0, 0, 1, 0, 0]


@pytest.mark.parametrize("helper", [hot_to_word, hot_to_bin], ids=["word", "binary"])
def test_one_hot_conversion_resumes_after_input_assignment(helper):
    solver = Solver()
    h = [Wire(f"h{i}", k=3) for i in range(8)]
    result = helper(solver, h, prefix="decode")
    outputs = result if isinstance(result, list) else [result]
    solver.solve()
    assert all(wire.value is None for wire in outputs)

    for i, wire in enumerate(h):
        wire.set(int(i == 5))
    solver.solve()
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
    solver = Solver()
    x = Wire("x", k=width, value=None if deferred else value)
    result = word_to_hot(solver, x, prefix="encode")

    assert len(result) == 1 << width
    assert all(wire.k == width for wire in result)
    # Gate builders should not evaluate the circuit themselves.
    assert all(wire.value is None for wire in result)

    # One width-k normalization join plus k-1 single-bit joins.
    joined_width = sum(
        gate[1].k for gate in solver.constraints if gate[0] == Constraint.JOIN
    )
    assert joined_width == 2 * width - 1

    if deferred:
        solver.solve()
        assert all(wire.value is None for wire in result)
        x.set(value)

    solver.solve()

    assert [wire.value for wire in result] == [
        int(index == value) for index in range(1 << width)
    ]
    assert x.value == value
    # Check the construction's exact-division guarantee, independently of DIV's shift.
    for gate in solver.constraints:
        if gate[0] == Constraint.DIV:
            source, output = gate[1:]
            assert source.value is not None
            assert source.value % (1 << (source.k - output.k)) == 0


@pytest.mark.parametrize("width,value", BINARY_INPUTS)
def test_word_to_hot_round_trips(width, value):
    solver = Solver()
    x = Wire("x", k=width)
    h = word_to_hot(solver, x, prefix="encode")
    recovered_word = hot_to_word(solver, h, prefix="word")
    recovered_bits = hot_to_bin(solver, h, prefix="binary")
    x.set(value)

    solver.solve()

    assert recovered_word.value == value
    assert [wire.value for wire in recovered_bits] == binary_bits(value, width)


@pytest.mark.parametrize(
    "width,value,factor", [(2, 3, 3), (3, 5, 7), (4, 0, 15), (4, 15, 15)]
)
def test_word_to_hot_feeds_half_mul(width, value, factor):
    solver = Solver()
    x = Wire("x", k=width)
    arithmetic_hot = word_to_hot(solver, x, prefix="encode")
    # half_mul uses 1-bit controls; reduce the arithmetic one-hot entries first.
    controls = [Wire(f"control{i}", k=1) for i in range(len(arithmetic_hot))]
    for source, control in zip(arithmetic_hot, controls):
        solver.add_constraint(Constraint.MOD, a=source, output=control)
    product = half_mul(
        solver, controls, Wire("factor", k=width, value=factor), prefix="multiply"
    )
    x.set(value)

    solver.solve()

    assert product.value == (value * factor) % (1 << width)
