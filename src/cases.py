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


def load_case(
    path: str | Path,
) -> tuple[Evaluator, dict[str, Wire], dict[str, int | None]]:
    """Return a fresh evaluator, named wires, and expected values without solving."""
    with Path(path).open() as stream:
        case = json.load(stream)

    wires = {}
    for specification in case["wires"]:
        name = specification["name"]
        if name in wires:
            raise ValueError(f"Duplicate wire name: {name}")
        wires[name] = Wire(**specification)

    evaluator = Evaluator()
    add_constraints(evaluator, case["constraints"], wires)

    expected = case["expected"]
    if not expected:
        raise ValueError("A test case must contain expected wire values")
    for name in expected:
        _lookup(wires, name)
    return evaluator, wires, expected
