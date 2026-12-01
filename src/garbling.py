from io import BytesIO

from cases import build_circuit, build_wires
from switch_system import Wire


def set_inputs(wires: dict[str, Wire], inputs: dict[str, int | None]):
    for name, value in inputs.items():
        wire = wires[name]
        if value is not None:
            wire.set(value)


def garble(circuit, inputs: dict[str, int | None]) -> bytes:
    wires = build_wires(circuit)
    set_inputs(wires, inputs)

    # TODO: Actually garble the circuit
    # This just does plaintext for now
    encoded = bytearray()
    for name, wire in wires.items():
        # 1 byte to indicate value known or unknown, followed by ~k bits of value
        if inputs.get(name) is None:
            encoded.append(0)
        else:
            encoded.append(1)
            encoded.extend(wire.value.to_bytes((wire.k + 7) // 8, "big"))
    return bytes(encoded)


def evaluate(circuit, garbled: bytes, inputs: dict[str, int | None]) -> dict[str, int | None]:
    evaluator, wires, outputs = build_circuit(circuit)
    values = BytesIO(garbled)
    for wire in wires.values():
        if values.read(1) == b"\x01":
            wire.set(int.from_bytes(values.read((wire.k + 7) // 8), "big"))
    set_inputs(wires, inputs)
    evaluator.solve()
    return {name: wire.value for name, wire in outputs.items()}
