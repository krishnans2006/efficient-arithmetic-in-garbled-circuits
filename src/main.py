import sys
from pathlib import Path

from cases import load_case
from garbling import decode, encode, evaluate, garble


GARBLED_FILE = Path("garbled.bin")
CIRCUIT_LENGTH_BYTES = 8


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "garbler":
        case_path = args[1]
        system, wires, expected = load_case(case_path)
        circuit, wire_order = garble(system, {name: wires[name] for name in expected})
        with GARBLED_FILE.open("wb") as stream:
            stream.write(len(circuit).to_bytes(CIRCUIT_LENGTH_BYTES, "big"))
            stream.write(circuit)
            stream.write(encode(wire_order))
    elif args == ["evaluator"]:
        with GARBLED_FILE.open("rb") as stream:
            circuit_length = int.from_bytes(stream.read(CIRCUIT_LENGTH_BYTES), "big")
            circuit = stream.read(circuit_length)
            encoded_inputs = stream.read()
        print(decode(evaluate(circuit, encoded_inputs)))
    else:
        print("Usage:", file=sys.stderr)
        print("  python src/main.py garbler CASE.json", file=sys.stderr)
        print("  python src/main.py evaluator", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
