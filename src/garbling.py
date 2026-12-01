import json
from io import BytesIO

from cases import add_constraints
from switch_system import Constraint, Evaluator, SwitchSystem, Wire


def garble(system: SwitchSystem, outputs: dict[str, Wire]) -> tuple[bytes, tuple[Wire, ...]]:
    # Just exports the switch system as a JSON circuit description

    # Assign a unique ID to each wire
    wire_ids: dict[Wire, str] = {}

    def wire_id(wire: Wire) -> str:
        return wire_ids.setdefault(wire, str(len(wire_ids)))

    constraints = []
    for kind, *arguments in system.constraints:
        gate = {"type": kind.name}
        match kind:
            case Constraint.JOIN:
                a, b = arguments
                gate.update(a=wire_id(a), b=wire_id(b))
            case Constraint.SWITCH:
                a, control, b = arguments
                gate.update(a=wire_id(a), control=wire_id(control), b=wire_id(b))
            case Constraint.AFFINE:
                coefficients, constant, output = arguments
                gate.update(
                    coefficients={wire_id(wire): value for wire, value in coefficients.items()},
                    constant=constant,
                    output=wire_id(output),
                )
            case Constraint.MOD | Constraint.DIV:
                a, output = arguments
                gate.update(a=wire_id(a), output=wire_id(output))
        constraints.append(gate)

    output_ids = {name: wire_id(wire) for name, wire in outputs.items()}
    circuit = {
        "wires": [{"name": wire.name, "k": wire.k} for wire in wire_ids],
        "constraints": constraints,
        "outputs": output_ids,
    }
    return json.dumps(circuit).encode("utf-8"), tuple(wire_ids)


def encode(wires: tuple[Wire, ...]) -> bytes:
    # 1 byte to indicate value known or unknown, followed by ~k bits of value
    # Note: Just plaintext for now
    encoded = bytearray()
    for wire in wires:
        encoded.append(wire.value is not None)
        if wire.value is not None:
            encoded.extend(wire.value.to_bytes((wire.k + 7) // 8, "big"))
    return bytes(encoded)


def evaluate(circuit: bytes, encoded_inputs: bytes) -> dict[str, Wire]:
    # Reconstruct the switch system from JSON (garble)
    description = json.loads(circuit)
    wires = {
        str(index): Wire(**specification)
        for index, specification in enumerate(description["wires"])
    }
    values = BytesIO(encoded_inputs)
    for wire in wires.values():
        if values.read(1) == b"\x01":
            wire.set(int.from_bytes(values.read((wire.k + 7) // 8), "big"))

    evaluator = Evaluator()
    add_constraints(evaluator, description["constraints"], wires)
    evaluator.solve()
    return {name: wires[wire_id] for name, wire_id in description["outputs"].items()}


def decode(outputs: dict[str, Wire]) -> dict[str, int | None]:
    return {name: wire.value for name, wire in outputs.items()}
