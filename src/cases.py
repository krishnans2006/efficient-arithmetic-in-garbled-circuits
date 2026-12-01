"""Load plaintext switch-system test cases from JSON."""

import json
from pathlib import Path

from switch_system import Constraint, Evaluator, SwitchSystem, Wire


def _lookup(wires, name):
    if name not in wires:
        raise ValueError(f"Unknown wire: {name}")
    return wires[name]


def add_constraints(system: SwitchSystem, specifications, wires: dict[str, Wire]):
    for index, specification in enumerate(specifications):
        arguments = dict(specification)
        kind = arguments.pop("type")
        try:
            constraint_type = Constraint[kind]
        except KeyError:
            raise ValueError(f"Constraint {index}: unknown type {kind!r}") from None

        for field in ("a", "b", "control", "output"):
            if field in arguments:
                arguments[field] = _lookup(wires, arguments[field])
        if "coefficients" in arguments:
            arguments["coefficients"] = {
                _lookup(wires, name): coefficient
                for name, coefficient in arguments["coefficients"].items()
            }
        system.add_constraint(constraint_type, **arguments)


def read_json(path: str | Path):
    with Path(path).open() as stream:
        return json.load(stream)


def build_wires(circuit) -> dict[str, Wire]:
    wires = {}
    for specification in circuit["wires"]:
        name = specification["name"]
        if name in wires:
            raise ValueError(f"Duplicate wire name: {name}")
        wires[name] = Wire(**specification)
    return wires


def build_circuit(circuit) -> tuple[Evaluator, dict[str, Wire], dict[str, Wire]]:
    wires = build_wires(circuit)
    evaluator = Evaluator()
    add_constraints(evaluator, circuit["constraints"], wires)
    if not circuit["outputs"]:
        raise ValueError("A circuit must contain output wires")
    outputs = {name: _lookup(wires, name) for name in circuit["outputs"]}
    return evaluator, wires, outputs
