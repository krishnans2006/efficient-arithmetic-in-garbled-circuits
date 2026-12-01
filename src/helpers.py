from switch_system import Constraint, SwitchSystem, Wire


def scale(
    solver: SwitchSystem,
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
    solver: SwitchSystem,
    h: list[Wire],
    y: Wire,
    prefix: str,
) -> Wire:
    s, scaled = scale(solver, h, k = y.k, prefix=prefix)
    solver.add_constraint(Constraint.JOIN, a = s, b = y)
    product_wire = Wire(name=f"{prefix}.product", k = y.k)
    solver.add_constraint(Constraint.AFFINE, coefficients= {wire : i for i, wire in enumerate(scaled)}, constant= 0, output=product_wire)
    return product_wire

def bin_to_hot(
    solver: SwitchSystem,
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

def hot_to_word(
    solver: SwitchSystem,
    h: list[Wire],
    prefix: str
) -> Wire:
    output = Wire(f"{prefix}.word", k = h[0].k)
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients = {
            wire: i for i, wire in enumerate(h)
        },
        constant = 0,
        output = output
    )
    return output

def hot_to_bin(
    solver: SwitchSystem,
    h: list[Wire],
    prefix: str
) -> list[Wire]:
    bit_length = len(h).bit_length() - 1
    output = [Wire(f"{prefix}.bin{i}", k = 1) for i in range(bit_length)]

    modded_wires = [Wire(f"{prefix}.modded{i}", k = 1) for i in range(len(h))]
    for i in range(len(h)):
        solver.add_constraint(
            Constraint.MOD,
            a = h[i],
            output = modded_wires[i]
        )
    
    for i in range(bit_length):
        bit_pos = bit_length - 1 - i
        mask = 1 << bit_pos
        coefficients = {
            wire: 1 for index, wire in enumerate(modded_wires) if index & mask
        }
        solver.add_constraint(
            Constraint.AFFINE,
            coefficients = coefficients,
            constant = 0,
            output = output[i]
        )
    return output


def word_to_hot(
    solver: SwitchSystem,
    x: Wire,
    prefix: str
) -> list[Wire]:
    def solve_bin(
        solver: SwitchSystem,
        h: list[Wire],
        prefix: str,
        i: int
    ) -> list[Wire]:
        if i == 0:
            one = Wire(f"{prefix}.one", k = x.k, value = 1)
            solver.add_constraint(
                Constraint.JOIN,
                a = h[0],
                b = one
            )
            modded_x = binx[-1]
            solver.add_constraint(
                Constraint.MOD,
                a = x,
                output = modded_x
            )
            return [modded_x]
        else:
            word = hot_to_word(solver, h, prefix=f"{prefix}.low")
            msb_sub = Wire(f"{prefix}.msbsub", k = x.k)
            solver.add_constraint(
                Constraint.AFFINE,
                coefficients = {x: 1, word: -1},
                constant = 0,
                output = msb_sub
            )
            msb_div = Wire(f"{prefix}.msbdiv", k = x.k - i)
            solver.add_constraint(
                Constraint.DIV,
                a = msb_sub,
                output = msb_div
            )
            msb = binx[x.k - 1 - i]
            solver.add_constraint(
                Constraint.MOD,
                a = msb_div,
                output = msb
            )
            mid = len(h)//2
            h_l = h[:mid]
            h_r = h[mid:]
            h_combined = [Wire(f"{prefix}.hcombined{i}", k = x.k) for i in range(mid)]
            for j in range(mid):
                solver.add_constraint(
                    Constraint.AFFINE,
                    coefficients = {h_l[j]: 1, h_r[j]: 1},
                    constant = 0,
                    output = h_combined[j]
                )
            lsbs = solve_bin(solver, h_combined, f"{prefix}.solvebin{i}", i-1)
            return [msb] + lsbs

    binx = [
        Wire(f"{prefix}.bit{i}", k=1)
        for i in range(x.k)
    ]
    h_bin = bin_to_hot(solver, binx, f"{prefix}.hbin")
    zero = Wire(f"{prefix}.zero", k = x.k, value = 0)
    h_arith = [
        Wire(f"{prefix}.harith{i}", k =x.k)
        for i in range(1 << x.k)
    ]
    for control, output in zip(h_bin, h_arith):
        solver.add_constraint(
            Constraint.SWITCH,
            a = zero,
            control = control,
            b = output
        )
    mid = len(h_arith)//2
    h_l = h_arith[:mid]
    h_r = h_arith[mid:]
    h_combined = [Wire(f"{prefix}.hcombined{i}", k = x.k) for i in range(mid)]
    for i in range(mid):
        solver.add_constraint(
            Constraint.AFFINE,
            coefficients = {h_l[i]: 1, h_r[i]: 1},
            constant = 0,
            output = h_combined[i]
        )
    solve_bin(solver, h_combined, f"{prefix}.solvebin{x.k-1}", x.k-1)
    return h_arith


def set_inputs(wires: dict[str, Wire], inputs: dict[str, int | None]):
    for name, value in inputs.items():
        wire = wires[name]
        if value is not None:
            wire.set(value)
