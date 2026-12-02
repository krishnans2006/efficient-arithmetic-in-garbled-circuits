import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue

import pytest

from cases import build_circuit, read_json
from evaluate import evaluate
from garble import garble
from ot import ot_send
from switch_system import Constraint, Evaluator, Wire

DATA = Path(__file__).parent / "data"
EXAMPLES = DATA.parent.parent / "examples"
CASES = sorted(DATA.glob("*_expected.json"))


def run_session(circuit, garbler_inputs, evaluator_inputs):
    material, tables = garble(circuit, garbler_inputs)
    requests, replies = Queue(), Queue()

    def send_input_labels():
        for messages in tables:
            ot_send(messages, send=replies.put, recv=lambda: requests.get(timeout=10))

    with ThreadPoolExecutor(max_workers=1) as executor:
        sender = executor.submit(send_input_labels)
        try:
            return evaluate(circuit, material, evaluator_inputs,
                            send=requests.put, recv=lambda: replies.get(timeout=10))
        finally:
            sender.result()


@pytest.mark.parametrize("path", CASES, ids=lambda path: path.stem)
def test_json_case(path):
    instantiation = path.stem.removesuffix("_expected")
    circuit_name, _ = instantiation.rsplit("_", 1)
    circuit = read_json(EXAMPLES / f"{circuit_name}.json")
    garbler_inputs = read_json(DATA / f"{instantiation}_inputs_garbler.json")
    evaluator_inputs = read_json(DATA / f"{instantiation}_inputs_evaluator.json")
    expected = read_json(path)
    assert run_session(circuit, garbler_inputs, evaluator_inputs) == expected


def test_cases_have_independent_state():
    circuit = read_json(EXAMPLES / "scale_mod_div.json")
    evaluator_inputs = read_json(DATA / "scale_mod_div_1_inputs_evaluator.json")
    first = run_session(circuit, {"input_scalar": 100}, evaluator_inputs)
    second = run_session(circuit, {"input_scalar": 4}, evaluator_inputs)
    assert first["y2"] == 100
    assert second["y2"] == 4


@pytest.mark.parametrize("kind", list(Constraint))
def test_invalid_widths_are_rejected(kind):
    a, b = Wire("a", 4), Wire("b", 3)
    arguments = {
        Constraint.JOIN: {"a": a, "b": b},
        Constraint.SWITCH: {"a": a, "b": b, "control": Wire("control", 1)},
        Constraint.AFFINE: {"coefficients": {a: 1}, "constant": 0, "output": b},
        Constraint.MOD: {"a": b, "output": a},
        Constraint.DIV: {"a": b, "output": a},
    }
    with pytest.raises(ValueError, match="width"):
        Evaluator().add_constraint(kind, **arguments[kind])


def test_conflicting_assignment_is_rejected():
    evaluator = Evaluator()
    evaluator.add_constraint(Constraint.JOIN, a=Wire("a", 3, 1), b=Wire("b", 3, 2))
    with pytest.raises(ValueError, match="Conflict"):
        evaluator.solve()


@pytest.mark.parametrize("problem", ["duplicate", "reference", "type", "output"])
def test_invalid_json_circuit(tmp_path, problem):
    circuit = {
        "wires": [{"name": "x", "k": 2}],
        "constraints": [],
        "outputs": ["x"],
    }
    if problem == "duplicate":
        circuit["wires"].append({"name": "x", "k": 2})
    elif problem == "reference":
        circuit["constraints"] = [{"type": "JOIN", "a": "x", "b": "missing"}]
    elif problem == "type":
        circuit["constraints"] = [{"type": "TYPO"}]
    else:
        circuit["outputs"] = ["missing"]
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(circuit))
    with pytest.raises(ValueError):
        build_circuit(read_json(path))
