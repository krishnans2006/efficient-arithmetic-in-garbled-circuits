"""Build word-input short arithmetic for the garbler/evaluator circuit format."""

from shorts import short_add, short_mul, short_scale, short_subtract, short_to_word, word_to_short
from switch_system import Constraint, SwitchSystem, Wire


def build_short_circuit(operation: str, k: int, *, factor: int = 3) -> tuple[dict, dict]:
    """Return a public circuit and the garbler's private construction-time assignments.

    The evaluator supplies x. For binary operations the garbler also supplies y.
    Each construction samples fresh masks, including the mask product for multiplication.
    """
    system = SwitchSystem()
    x = word_to_short(system, Wire("x", k), "left")
    if operation == "scale":
        result = short_scale(system, x, factor, "op")
    else:
        binary = {"add": short_add, "subtract": short_subtract, "multiply": short_mul}
        if operation not in binary:
            raise ValueError(f"Unknown short operation: {operation}")
        y = word_to_short(system, Wire("y", k), "right")
        result = binary[operation](system, x, y, "op")
    output = short_to_word(system, result, "result")

    return export_circuit(system, ["x"], output)


def export_circuit(system: SwitchSystem, evaluator_inputs: list[str], output: Wire) -> tuple[dict, dict]:
    """Serialize a word-output circuit and separate its garbler-supplied wire values."""
    wires = sorted(system.wires, key=lambda wire: wire.name)
    if len({wire.name for wire in wires}) != len(wires):
        raise ValueError("Generated short circuit contains duplicate wire names")
    # Even fixed source values go through the garbler input channel. The public
    # circuit therefore never contains a mask, a mask bit, or a mask product.
    private = {wire.name: wire.value for wire in wires if wire.value is not None}
    constraints = []
    for kind, *args in system.constraints:
        if kind == Constraint.AFFINE:
            coefficients, constant, out = args
            gate = dict(
                coefficients={w.name: c for w, c in coefficients.items()},
                constant=constant,
                output=out.name,
            )
        elif kind == Constraint.SWITCH:
            a, control, b = args
            gate = dict(a=a.name, control=control.name, b=b.name)
        elif kind == Constraint.JOIN:
            a, b = args
            gate = dict(a=a.name, b=b.name)
        elif kind in (Constraint.MOD, Constraint.DIV):
            a, out = args
            gate = dict(a=a.name, output=out.name)
        else:
            raise ValueError(f"Unknown constraint: {kind}")
        constraints.append({"type": kind.name, **gate})

    circuit = {
        "wires": [{"name": w.name, "k": w.k} for w in wires],
        "constraints": constraints,
        "evaluator_inputs": list(evaluator_inputs),
        "outputs": [output.name],
    }
    return circuit, private
