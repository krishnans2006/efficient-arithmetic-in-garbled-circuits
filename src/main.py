import sys
from pathlib import Path

from cases import read_json
from evaluate import evaluate
from garble import garble


GARBLED_FILE = Path("garbled.bin")


def main():
    args = sys.argv[1:]
    if len(args) != 3 or args[0] not in ("garbler", "evaluator"):
        print("Usage:", file=sys.stderr)
        print("  python src/main.py garbler CIRCUIT.json GARBLER_INPUTS.json", file=sys.stderr)
        print("  python src/main.py evaluator CIRCUIT.json EVALUATOR_INPUTS.json", file=sys.stderr)
        sys.exit(1)

    role, circuit_path, inputs_path = args
    circuit = read_json(circuit_path)
    inputs = read_json(inputs_path)
    if role == "garbler":
        GARBLED_FILE.write_bytes(garble(circuit, inputs))
    else:
        print(evaluate(circuit, GARBLED_FILE.read_bytes(), inputs))


if __name__ == "__main__":
    main()
