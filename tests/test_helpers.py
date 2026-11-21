import pytest

from src.helpers import half_mul, scale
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
