#!/usr/bin/env python3
"""Run the repository's offline experiments with a fixed seed.

Quick mode uses small deterministic synthetic data and is suitable for smoke
checks. Full mode runs the existing M5/M10 corpus analyses and the 10-million
member Bloom verification; it can take a long time and requires local optional
dependencies/data. No plaintext test passwords are copied into result files.

    python experiments/run_all.py --quick
    python experiments/run_all.py --seed 20261228
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import random
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_SEED = 20261228


def _write_synthetic_corpus(path: Path, seed: int, count: int = 1800) -> None:
    """Create a deterministic, explicitly artificial corpus for quick M10 runs."""
    rng = random.Random(seed)
    bases = [
        "password", "welcome", "qwerty", "matkhau", "vietnam", "letmein",
        "sunshine", "dragon", "correcthorse", "coffee", "bluebird", "hanoi",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for index in range(count):
            base = bases[index % len(bases)]
            salt = rng.randrange(10_000_000)
            handle.write(f"{base}{salt:07d}{'!' if index % 3 == 0 else ''}\n")


def _run_command(name: str, command: list[str], log_dir: Path) -> dict[str, Any]:
    log_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = log_dir / f"{name}.stdout.log"
    stderr_path = log_dir / f"{name}.stderr.log"
    started = time.perf_counter()
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        status = "passed" if result.returncode == 0 else "failed"
        stdout_path.write_text(result.stdout, encoding="utf-8", errors="replace")
        stderr_path.write_text(result.stderr, encoding="utf-8", errors="replace")
        detail = None if result.returncode == 0 else f"process returned {result.returncode}"
        return {
            "name": name,
            "status": status,
            "return_code": result.returncode,
            "elapsed_seconds": time.perf_counter() - started,
            "command": command,
            "stdout_log": str(stdout_path.relative_to(ROOT)),
            "stderr_log": str(stderr_path.relative_to(ROOT)),
            "detail": detail,
        }
    except OSError as exc:
        stderr_path.write_text(str(exc), encoding="utf-8")
        return {
            "name": name,
            "status": "failed",
            "return_code": None,
            "elapsed_seconds": time.perf_counter() - started,
            "command": command,
            "stdout_log": str(stdout_path.relative_to(ROOT)),
            "stderr_log": str(stderr_path.relative_to(ROOT)),
            "detail": str(exc),
        }


def _skip(name: str, reason: str) -> dict[str, Any]:
    return {"name": name, "status": "skipped", "detail": reason}


def _write_svg(path: Path, rows: list[dict[str, Any]]) -> None:
    width, row_height, left, top = 900, 34, 250, 48
    usable = [row for row in rows if row.get("elapsed_seconds") is not None]
    max_value = max((float(row["elapsed_seconds"]) for row in usable), default=1.0) or 1.0
    height = top + row_height * max(1, len(rows)) + 32
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="24" y="28" font-family="sans-serif" font-size="18">PassAudit reproducible experiment run</text>',
    ]
    for index, row in enumerate(rows):
        y = top + index * row_height
        name = row["name"]
        status = row["status"]
        parts.append(f'<text x="{left - 10}" y="{y + 17}" text-anchor="end" font-family="sans-serif" font-size="12">{name}</text>')
        if row.get("elapsed_seconds") is not None:
            bar = (width - left - 140) * float(row["elapsed_seconds"]) / max_value
            parts.append(f'<rect x="{left}" y="{y}" width="{bar:.1f}" height="19" rx="3" fill="#167d73"/>')
            label = f"{row['elapsed_seconds']:.2f} s — {status}"
        else:
            label = f"{status}: {row.get('detail', '')}"
        parts.append(f'<text x="{left + 6}" y="{y + 15}" font-family="sans-serif" font-size="11">{label}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def run_all(*, quick: bool, seed: int, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    logs = output_dir / "logs"
    benchmark_dir = output_dir / "benchmark"
    bloom_dir = output_dir / "bloom"
    m10_dir = output_dir / "m10"
    m5_dir = output_dir / "m5"
    records: list[dict[str, Any]] = []
    python = sys.executable

    benchmark_command = [python, str(ROOT / "experiments" / "benchmark.py"), "--seed", str(seed), "--phase", "after", "--output-dir", str(benchmark_dir)]
    if quick:
        benchmark_command.append("--quick")
    records.append(_run_command("benchmark", benchmark_command, logs))

    bloom_output = bloom_dir / "bloom.bin"
    bloom_report = bloom_dir / "build_report.json"
    if quick:
        bloom_command = [
            python, str(ROOT / "experiments" / "build_bloom.py"), "--synthetic", "5000",
            "--output", str(bloom_output), "--report", str(bloom_report),
            "--negatives", "2000", "--member-sample", "1000", "--seed", str(seed),
        ]
    else:
        bloom_command = [
            python, str(ROOT / "experiments" / "build_bloom.py"), "--demo-check",
            "--output", str(bloom_output), "--report", str(bloom_report), "--seed", str(seed),
        ]
    records.append(_run_command("bloom_build_verify", bloom_command, logs))

    corpus = output_dir / "synthetic_corpus.txt"
    if quick:
        _write_synthetic_corpus(corpus, seed)
        m10_command = [
            python, str(ROOT / "experiments" / "compare_markov_pcfg.py"),
            "--input", str(corpus), "--test-size", "30", "--samples", "40",
            "--seed", str(seed), "--max-exponent", "8", "--output-dir", str(m10_dir),
            "--no-zxcvbn",
        ]
        records.append(_run_command("markov_pcfg_synthetic_quick", m10_command, logs))
        records.append(_skip("eval_strength_m5", "Quick mode omits N2's required 100,000-test corpus run."))
    else:
        data = ROOT / "data" / "raw" / "xato-net-10-million-passwords.txt"
        if not data.is_file():
            records.append(_skip("eval_strength_m5", f"Corpus not found: {data}"))
            records.append(_skip("compare_markov_pcfg_m10", f"Corpus not found: {data}"))
        else:
            if importlib.util.find_spec("zxcvbn") is None:
                records.append(_skip("eval_strength_m5", "Optional zxcvbn package is not installed."))
            else:
                m5_command = [
                    python, str(ROOT / "experiments" / "eval_strength.py"), "--input", str(data),
                    "--seed", str(seed), "--output-dir", str(m5_dir),
                ]
                records.append(_run_command("eval_strength_m5", m5_command, logs))
            m10_command = [
                python, str(ROOT / "experiments" / "compare_markov_pcfg.py"), "--input", str(data),
                "--seed", str(seed), "--output-dir", str(m10_dir),
            ]
            records.append(_run_command("compare_markov_pcfg_m10", m10_command, logs))

    payload = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "mode": "quick" if quick else "full",
        "machine": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "node": _command_version("node"),
            "docker": _command_version("docker"),
        },
        "experiments": records,
        "outputs": [str(output_dir / "run_all.json"), str(output_dir / "run_all.md"), str(output_dir / "run_all.svg")],
    }
    json_path = output_dir / "run_all.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    _write_markdown(payload, output_dir / "run_all.md")
    _write_svg(output_dir / "run_all.svg", records)
    return payload


def _command_version(command: str) -> str | None:
    executable = shutil.which(command)
    if executable is None:
        return None
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = (result.stdout or result.stderr).strip().splitlines()
    return value[0] if result.returncode == 0 and value else None


def _write_markdown(payload: dict, path: Path) -> None:
    machine = payload["machine"]
    lines = [
        "# Reproducible PassAudit experiment run",
        "",
        f"Mode: **{payload['mode']}** | Seed: `{payload['seed']}` | Generated UTC: `{payload['generated_at_utc']}`.",
        f"Machine: {machine['os']} | Python {machine['python']} | Node {machine['node'] or 'not installed'} | Docker {machine['docker'] or 'not installed'}.",
        "",
        "| Experiment | Status | Elapsed seconds | Detail |",
        "|---|---|---:|---|",
    ]
    for item in payload["experiments"]:
        elapsed = f"{item['elapsed_seconds']:.3f}" if item.get("elapsed_seconds") is not None else "n/a"
        detail = (item.get("detail") or "").replace("|", "/")
        lines.append(f"| `{item['name']}` | {item['status']} | {elapsed} | {detail} |")
    lines.extend(["", "Logs and per-experiment JSON/CSV/SVG files are stored under this results directory.", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="small synthetic runs; skips N2's full corpus analysis")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "m12")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_all(quick=args.quick, seed=args.seed, output_dir=args.output_dir)
    print(json.dumps({
        "mode": result["mode"],
        "seed": result["seed"],
        "statuses": {item["name"]: item["status"] for item in result["experiments"]},
        "output_dir": str(args.output_dir),
    }, ensure_ascii=False, indent=2))
    return 0 if all(item["status"] != "failed" for item in result["experiments"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
