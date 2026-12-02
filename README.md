# Efficient Arithmetic in Garbled Circuits

An Implementation of [Efficient Arithmetic in Garbled Circuits](https://doi.org/10.1007/978-3-031-58740-5_1).

## Usage

```sh
python src/main.py garbler CIRCUIT.json GARBLER_INPUTS.json
python src/main.py evaluator CIRCUIT.json EVALUATOR_INPUTS.json
```

Both parties read the same circuit definition and supply their own inputs. The garbler writes `garbled.bin` in the current working directory, using its own inputs. The evaluator reads the garbled circuit, applies its own inputs, evaluates the switch system, and prints the outputs.

## Running tests

Install [uv](https://docs.astral.sh/uv/) and run:

```sh
uv sync
uv run python -c "import oqs"
uv run pytest
```

The `import oqs` step loads the native library used by the OT tests. On a fresh
machine the wrapper may download and build liboqs once, which requires Git,
CMake, and a C compiler. Running this step separately shows its build output.

## JSON test cases

Circuit definitions are placed in `examples/<circuit-name>.json`. Each circuit defines:

- `wires`: a list of objects with a unique `name`, bit width `k`, and optional
  public constant `value`.
- `constraints`: a list of gates, using the uppercase `type` names below.
  Reference wires by name; the loader resolves names to `Wire` objects.
- `outputs`: a list of wire names to return after evaluation.

| Type | Required fields besides `type` |
| --- | --- |
| `JOIN` | `a`, `b` |
| `SWITCH` | `a`, `control`, `b` |
| `AFFINE` | `coefficients` (wire name to integer coefficient), `constant`, `output` |
| `MOD` | `a`, `output` |
| `DIV` | `a`, `output` |

Each test instantiation has three files in `tests/data/`. The prefix is
`<circuit-name>_<instantiation-index>`, so one circuit can have multiple
instantiations. Pytest automatically discovers cases by their `_expected.json` files.

- `_inputs_garbler.json` maps the garbler's input wire names to values.
- `_inputs_evaluator.json` maps the evaluator's input wire names to values.
- `_expected.json` maps output wire names to expected values. Use `null` for
  an output that should remain unknown.

Use `{}` for a party with no inputs. Values are reduced modulo `2**k`.
