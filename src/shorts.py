from switch_system import Constraint, SwitchSystem, Wire
from helpers import word_to_hot, hot_to_word, hot_to_bin, bin_to_hot, scale, half_mul
from boolean import binary_add, binary_subtract
import secrets


class Short:
    def __init__(self, H: list[Wire], a: Wire, a_bits: list[Wire]):
        self.H = H
        self.a = a
        self.a_bits = a_bits

def short_to_word(
        solver: SwitchSystem,
        s: Short,
        prefix: str
    ) -> Wire:
    word =  hot_to_word(solver, s.H, f"{prefix}.word")
    output = Wire(f"{prefix}.out", k = s.H[0].k)
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients = {word: 1, s.a: -1},
        constant = 0,
        output = output
    )
    return output

def word_to_short( 
    solver: SwitchSystem,
    x: Wire,
    prefix: str
) -> Short:
    
    k = x.k
    bit_values = [secrets.randbits(1) for _ in range(k)]
    alpha_value = int("".join(str(bit) for bit in bit_values), 2)
    
    a = Wire(f"{prefix}.alpha", k = k, value = alpha_value)
    alpha_bits = [
        Wire(f"{prefix}.alpha_bit{i}", k=1, value=bit)
        for i, bit in enumerate(bit_values)
    ]
    sum = Wire(f"{prefix}.sum", k = x.k)
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients = {x: 1, a: 1},
        constant = 0,
        output = sum
    )
    return Short(word_to_hot(solver, sum, f"{prefix}.hot"), a, alpha_bits)

def short_to_bin(
    solver: SwitchSystem,
    s: Short,
    prefix: str
) -> list[Wire]:
    h_bin = hot_to_bin(solver, s.H, f"{prefix}.h2b")
    output = binary_subtract(solver, h_bin, s.a_bits, f"{prefix}.s2b")
    return output

def bin_to_short(
    solver: SwitchSystem,
    x: list[Wire],
    prefix: str
) -> Short:
    k = len(x)
    bit_values = [secrets.randbits(1) for _ in range(k)]
    alpha_value = int("".join(str(bit) for bit in bit_values), 2)

    a = Wire(f"{prefix}.alpha", k = k, value = alpha_value)
    alpha_bits = [
        Wire(f"{prefix}.alpha_bit{i}", k=1, value=bit)
        for i, bit in enumerate(bit_values)
    ]
    
    sum_bits = binary_add(solver, x, alpha_bits, f"{prefix}.add")
    h_bits = bin_to_hot(solver, sum_bits, f"{prefix}.hot")
    if k == 1:
        return Short(h_bits, a, alpha_bits)
    scalar, h_words = scale(solver, h_bits, k, f"{prefix}.widen")

    one = Wire(f"{prefix}.one", k=k, value=1)
    solver.add_constraint(Constraint.JOIN, a=scalar, b=one)

    return Short(h_words, a, alpha_bits)

def short_add(
    solver: SwitchSystem,
    x: Short,
    y: Short,
    prefix: str
) -> Short:
    if x.a.k != y.a.k:
        raise ValueError("Short operands must have matching widths")

    x_word = short_to_word(solver, x, f"{prefix}.x")
    y_word = short_to_word(solver, y, f"{prefix}.y")

    result = Wire(f"{prefix}.sum", k=x_word.k)
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients={x_word: 1, y_word: 1},
        constant=0,
        output=result,
    )

    return word_to_short(solver, result, f"{prefix}.result")

def short_subtract(
    solver: SwitchSystem,
    x: Short,
    y: Short,
    prefix: str
) -> Short:
    if x.a.k != y.a.k:
        raise ValueError("Short operands must have matching widths")

    x_word = short_to_word(solver, x, f"{prefix}.x")
    y_word = short_to_word(solver, y, f"{prefix}.y")

    result = Wire(f"{prefix}.sum", k=x_word.k)
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients={x_word: 1, y_word: -1},
        constant=0,
        output=result,
    )

    return word_to_short(solver, result, f"{prefix}.result")

def short_scale(
    solver: SwitchSystem,
    x: Short,
    s: int,
    prefix: str
) -> Short:
    
    x_word = short_to_word(solver, x, f"{prefix}.x")
    
    result = Wire(f"{prefix}.scaled", k=x_word.k)
    solver.add_constraint(
        Constraint.AFFINE,
        coefficients={x_word: s},
        constant=0,
        output=result,
    )
    return word_to_short(solver, result, f"{prefix}.scaledword")

def short_mul(
    solver: SwitchSystem,
    x: Short,
    y: Short,
    prefix: str
) -> Short:
    hx, alpha = x.H, x.a
    hy, beta = y.H, y.a
    if x.a.k != y.a.k:
        raise ValueError("Short operands must have matching widths")
    y_word = short_to_word(solver, y, f"{prefix}.y")
    hx_bits = []

    for i, word in enumerate(x.H):
        bit = Wire(f"{prefix}.hx_bit{i}", k=1)
        solver.add_constraint(
            Constraint.MOD,
            a=word,
            output=bit,
        )
        hx_bits.append(bit)
    part1 = half_mul(solver, hx_bits, y_word, f"{prefix}.part1")

    hy_bits = []

    for i, word in enumerate(y.H):
        bit = Wire(f"{prefix}.hy_bit{i}", k=1)
        solver.add_constraint(
            Constraint.MOD,
            a=word,
            output=bit,
        )
        hy_bits.append(bit)
    part2 = half_mul(solver, hy_bits, alpha, f"{prefix}.part2")
    ab = Wire(f"{prefix}.ab", k = alpha.k, value = alpha.value * beta.value)
    xy = Wire(f"{prefix}.xy", k=x.a.k)

    solver.add_constraint(
        Constraint.AFFINE,
        coefficients={
            part1: 1,
            part2: -1,
            ab: 1,
        },
        constant=0,
        output=xy,
    )
    return word_to_short(solver, xy, f"{prefix}.xyshort")