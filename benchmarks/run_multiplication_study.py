"""Run the three experiments sequentially and render their report figures."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from bench_shorts import ROOT

HERE = Path(__file__).resolve().parent


def metadata(out, trials, seed, dot_seed):
    import oqs

    sources = [
        *sorted((ROOT / "src").glob("*.py")),
        ROOT / "uv.lock",
        HERE / "bench_shorts.py",
        HERE / "bench_material_breakdown.py",
        HERE / "bench_offset_tradeoff.py",
        HERE / "bench_dot_material.py",
        HERE / "study_session.py",
        HERE / "multiplication_study.gp",
        Path(__file__).resolve(),
    ]
    info = {
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version,
        "processor": platform.processor(),
        "trials_per_width": trials,
        "offset_seed": seed,
        "dot_product_seed": dot_seed,
        "security_bits": 128,
        "kem": "ML-KEM-768",
        "gate_hash": "AES-128 TMMO",
        "liboqs": oqs.oqs_version(),
        "dependencies": {name: version(name) for name in ("cryptography", "modularot")},
        "gnuplot": subprocess.check_output(["gnuplot", "--version"], text=True).strip(),
        "sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources
        },
    }
    (out / "metadata.json").write_text(json.dumps(info, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--trials", type=int, default=6)
    parser.add_argument("--seed", type=int, default=1209)
    parser.add_argument("--dot-seed", type=int, default=20261203)
    args = parser.parse_args()
    if args.trials < 2:
        parser.error("at least two measured pairs are required")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for script, options in (
        (
            "bench_offset_tradeoff.py",
            ["--out", out, "--trials", str(args.trials), "--seed", str(args.seed)],
        ),
        ("bench_material_breakdown.py", ["--out", out]),
        (
            "bench_dot_material.py",
            ["--out", out / "dot-material.csv", "--seed", str(args.dot_seed)],
        ),
    ):
        subprocess.run([sys.executable, HERE / script, *options], check=True, cwd=ROOT)
    subprocess.run(["gnuplot", HERE / "multiplication_study.gp"], check=True, cwd=out)
    metadata(out, args.trials, args.seed, args.dot_seed)


if __name__ == "__main__":
    main()
