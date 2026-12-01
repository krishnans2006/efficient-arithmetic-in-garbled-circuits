"""
Derived from https://raw.githubusercontent.com/emp-toolkit/emp-tool/0.3.0/emp-tool/circuits/integer.hpp
"""

import secrets

from switch_system import Constraint, SwitchSystem, Wire

def create_xor(
    solver: SwitchSystem,
    wires: list[Wire],
    prefix: str
) -> Wire:
    output = Wire(f"{prefix}.out", k=1)
    coefficients = {}
    for wire in wires:
        coefficients[wire] = (coefficients.get(wire, 0) + 1 ) % 2
    coefficients = {
        wire: coefficient
        for wire, coefficient in coefficients.items()
        if coefficient != 0
    }
    
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients=coefficients,
        constant = 0,
        output=output,
    )
    return output

def create_not(
    solver: SwitchSystem,
    wire: Wire,
    prefix: str
) -> Wire:
    output = Wire(f"{prefix}.out", k=1)
    one = Wire(f"{prefix}.one", k = 1, value = 1)
    coefficients = {wire: 1, one: 1}
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients=coefficients,
        constant = 0,
        output=output,
    )
    return output

def create_and(
    solver: SwitchSystem,
    x: Wire,
    y: Wire,
    prefix: str
):
    y_not = create_not(solver, y, f"{prefix}.not")
    z = Wire(f"{prefix}.out", k=1)
    solver.add_constraint(Constraint.SWITCH, a=x, control=y_not, b=z)
    zero = Wire(f"{prefix}.zero", k=1, value=0)
    z_confirm = Wire(f"{prefix}.other", k=1)
    solver.add_constraint(Constraint.SWITCH, a=zero, control=y, b=z_confirm)
    solver.add_constraint(Constraint.JOIN, a=z, b=z_confirm)
    return z

def create_oblivious_and(
    solver: SwitchSystem,
    x: list[Wire],
    y: list[Wire],
    prefix: str
):
    alpha = Wire(name=f"{prefix}.alpha", k=1, value=secrets.randbits(1))
    beta = Wire(name=f"{prefix}.beta", k=1, value=secrets.randbits(1))
    gamma = Wire(name=f"{prefix}.gamma", k=1, value=alpha.value * beta.value)
    yb = create_xor(solver, [y, beta], f"{prefix}.yb")
    xa = create_xor(solver, [x, alpha], f"{prefix}.xa")
    xyb = create_and(solver, x, yb, f"{prefix}.xyb")
    bxa = create_and(solver, beta, xa, f"{prefix}.bxa")
    xy = create_xor(solver, [xyb, bxa, gamma], f"{prefix}.xy")
    return xy

def binary_add(
    solver: SwitchSystem,
    a: list[Wire],
    b: list[Wire],
    prefix: str
) -> list[Wire]:
    if len(a) != len(b):
        raise ValueError("Operands must have matching lengths")
    if any(wire.k != 1 for wire in [*a, *b]):
        raise ValueError("Operands must contain bit wires")

    dest = []
    carry = Wire(f"{prefix}.carry0", k=1, value=0)
    for i in range(len(a) - 1, -1, -1):
        name = f"{prefix}.bit{i}"
        axc = create_xor(solver, [a[i], carry], f"{name}.axc")
        bxc = create_xor(solver, [b[i], carry], f"{name}.bc")
        dest.append(create_xor(solver, [a[i], bxc], f"{name}.sum"))
        if i > 0:
            t = create_oblivious_and(solver, axc, bxc, f"{name}.and")
            carry = create_xor(solver, [carry, t], f"{name}.carry")
    return list(reversed(dest))


def binary_subtract(solver: SwitchSystem, a: list[Wire], b: list[Wire], prefix: str) -> list[Wire]:
    if len(a) != len(b):
        raise ValueError("Operands must have matching lengths")
    if any(wire.k != 1 for wire in [*a, *b]):
        raise ValueError("Operands must contain bit wires")
    borrow = Wire(f"{prefix}.borrow0", k=1, value=0)
    dest = []
    for i in range(len(a) - 1, -1, -1):
        name = f"{prefix}.bit{i}"
        bxa = create_xor(solver, [a[i], b[i]], f"{name}.bxa")
        bxc = create_xor(solver, [borrow, b[i]], f"{name}.bxc")
        dest.append(create_xor(solver, [bxa, borrow], f"{name}.difference"))
        if i > 0:
            t = create_oblivious_and(solver, bxa, bxc, f"{name}.t")
            borrow = create_xor(solver, [borrow, t], f"{name}.borrow")
    return list(reversed(dest))