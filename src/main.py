import sys
from pathlib import Path

from cases import read_json
from evaluate import evaluate
from garble import garble

from multiprocessing.connection import Client, Listener

from ot import ot_send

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
    address = "./garbled.sock"

    if role == "garbler":
        material, ot_tables = garble(circuit, inputs)
        with Listener(address, family="AF_UNIX") as listener:
            print("Waiting for evaluator...", flush=True)
            with listener.accept() as conn:
                send, recv = conn.send_bytes, conn.recv_bytes
                conn.send_bytes(material)
                for messages in ot_tables:
                    ot_send(messages, send=send, recv=recv)
    else:
        with Client(address, family="AF_UNIX") as conn:
            send, recv = conn.send_bytes, conn.recv_bytes
            material = conn.recv_bytes()
            print(evaluate(circuit, material, inputs, send=send, recv=recv))


if __name__ == "__main__":
    main()
