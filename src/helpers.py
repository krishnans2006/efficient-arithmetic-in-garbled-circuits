from .main import Constraint, Solver, Wire


def scale(
    solver: Solver,
    h: list[Wire],
    k: int,
    prefix: str,
) -> tuple[Wire, list[Wire]]:
    zero = Wire(name=f"{prefix}.zero", k = k, value = 0)
    scaled = [
        Wire(f"{prefix}.scaled{i}", k = k)
        for i in range(len(h))
    ]
    scalar = Wire(name=f"{prefix}.scalar", k = k)
    for i in range(len(h)):
        solver.add_constraint(Constraint.SWITCH, a = zero, control = h[i], b = scaled[i])
    solver.add_constraint(Constraint.AFFINE, coefficients = {wire: 1 for wire in scaled}, constant = 0, output=scalar)
    return (scalar, scaled)


def half_mul(
    solver: Solver,
    h: list[Wire],
    y: Wire,
    prefix: str,
) -> Wire:
    # Call scale(), join its scalar to multiplier,
    # and create the weighted-sum constraint.
    s, scaled = scale(solver, h, k = y.k, prefix=prefix)
    solver.add_constraint(Constraint.JOIN, a = s, b = y)
    product_wire = Wire(name=f"{prefix}.product", k = y.k)
    solver.add_constraint(Constraint.AFFINE, coefficients= {wire : i for i, wire in enumerate(scaled)}, constant= 0, output=product_wire)
    return product_wire

def bin_to_hot(
    solver: Solver,
    x: list[Wire],
    prefix: str
) -> list[Wire]:
    if len(x) == 1:
        not_bit = Wire(f"{prefix}.not", k=1)
        solver.add_constraint(
            Constraint.AFFINE,
            coefficients= {x[0]: 1},
            constant = 1,
            output = not_bit
        )
        return [not_bit, x[0]]
    h = bin_to_hot(solver, x[1:], prefix=f"{prefix}.tail")
    s, scaled = scale(solver, h, 1, prefix)
    solver.add_constraint(
        Constraint.JOIN,
        a = s,
        b = x[0]
    )
    first = [Wire(name=f"{prefix}.first{i}", k = 1) for i in range(len(h))]
    for i in range(len(h)):
        solver.add_constraint(
            Constraint.AFFINE,
            coefficients = {h[i]: 1,
                            scaled[i]: 1},
            constant = 0,
            output=first[i]
        )
    return first + scaled