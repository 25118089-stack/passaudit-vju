#!/usr/bin/env python3
"""Repeatable M12 micro-benchmarks, environment capture, and cProfile artifacts.

Examples:
    python experiments/benchmark.py                    # R=30, optimized phase
    python experiments/benchmark.py --quick            # R=3 smoke run
    python experiments/benchmark.py --phase before --output-dir results/m12/before

Results contain no real passwords or corpus rows. The DFA comparison uses the
same policy and length range in the old DP route and the current auto-selected
route; ``core/dfa.py``'s auto cost model is the optimization under measurement.
"""
from __future__ import annotations

import argparse
import cProfile
import json
import math
import os
import platform
import pstats
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.bloom import DEFAULT_MAX_BYTES, DESIGN_N, BloomFilter
from core.counting import count_len
from core.dfa import PolicyDFA
from core.markov import MarkovModel
from core.monte_carlo import MonteCarloGuessEstimator

DEFAULT_SEED = 20261228
DEFAULT_REPEATS = 30


def _total_memory_bytes() -> int | None:
    if os.name == "nt":
        try:
            import ctypes

            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
        except (AttributeError, OSError, TypeError):
            return None
    try:
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (AttributeError, OSError, ValueError):
        return None


def _command_version(command: str, args: list[str] | None = None) -> str | None:
    executable = shutil.which(command)
    if executable is None:
        return None
    try:
        completed = subprocess.run(
            [executable, *(args or ["--version"])],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = (completed.stdout or completed.stderr).strip().splitlines()
    return value[0] if completed.returncode == 0 and value else None


def machine_info() -> dict:
    return {
        "os": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "cpu": platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER") or "unknown",
        "logical_cpu_count": os.cpu_count(),
        "ram_total_bytes": _total_memory_bytes(),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "node": _command_version("node"),
        "npm": _command_version("npm"),
        "docker": _command_version("docker"),
    }


def _quantile(sorted_values: list[float], probability: float) -> float:
    """Linear interpolation quantile (same convention as NumPy's default)."""
    if not sorted_values:
        raise ValueError("Cần ít nhất một phép đo")
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def summarize(samples_seconds: list[float]) -> dict:
    ordered = sorted(samples_seconds)
    q1 = _quantile(ordered, 0.25)
    q3 = _quantile(ordered, 0.75)
    return {
        "n": len(ordered),
        "unit": "ms",
        "median_ms": statistics.median(ordered) * 1000,
        "q1_ms": q1 * 1000,
        "q3_ms": q3 * 1000,
        "iqr_ms": (q3 - q1) * 1000,
        "min_ms": ordered[0] * 1000,
        "max_ms": ordered[-1] * 1000,
        "samples_ms": [sample * 1000 for sample in samples_seconds],
    }


def measure(function: Callable[[], object], repeats: int) -> list[float]:
    values: list[float] = []
    for _ in range(repeats):
        started = time.perf_counter_ns()
        function()
        values.append((time.perf_counter_ns() - started) / 1_000_000_000)
    return values


def _profile(function: Callable[[], object], output: Path, limit: int = 12) -> dict:
    profiler = cProfile.Profile()
    profiler.runcall(function)
    profiler.dump_stats(str(output))
    stats = pstats.Stats(profiler).strip_dirs().sort_stats("cumulative")
    top = sorted(stats.stats.items(), key=lambda item: item[1][3], reverse=True)[:limit]
    return {
        "file": str(output),
        "total_calls": stats.total_calls,
        "primitive_calls": stats.prim_calls,
        "total_time_seconds": stats.total_tt,
        "top_cumulative": [
            {
                "function": f"{name[0]}:{name[1]}:{name[2]}",
                "calls": values[1],
                "self_seconds": values[2],
                "cumulative_seconds": values[3],
            }
            for name, values in top
        ],
        "text": _profile_text(profiler, limit),
    }


def _profile_text(profiler: cProfile.Profile, limit: int) -> str:
    import io

    stream = io.StringIO()
    pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats("cumulative").print_stats(limit)
    return stream.getvalue()


def _extension_eval_samples(repeats: int, seed: int, iterations: int = 100) -> tuple[list[float], str | None]:
    """Compile the real TypeScript evaluator with the local TS compiler and time it in Node."""
    node = shutil.which("node")
    if not node:
        return [], "Node.js is not installed; extension evaluation could not be measured."
    compiler_candidates = [
        ROOT / "extension" / "node_modules" / "typescript" / "bin" / "tsc",
        ROOT / "frontend" / "node_modules" / "typescript" / "bin" / "tsc",
    ]
    compiler = next((path for path in compiler_candidates if path.is_file()), None)
    if compiler is None:
        return [], "Node.js exists, but neither frontend nor extension TypeScript dependencies are installed."

    sources = [
        ROOT / "extension" / "src" / "evaluator.ts",
        ROOT / "extension" / "src" / "patterns.ts",
        ROOT / "extension" / "src" / "dictionary.ts",
        ROOT / "extension" / "src" / "bloomReader.ts",
    ]
    with tempfile.TemporaryDirectory(prefix="passaudit-ext-bench-") as temp_name:
        temp = Path(temp_name)
        compiled = subprocess.run(
            [
                node, str(compiler), "--target", "ES2022", "--module", "commonjs",
                "--moduleResolution", "node", "--lib", "ES2022,DOM", "--skipLibCheck",
                "--rootDir", str(ROOT / "extension" / "src"), "--outDir", str(temp),
                *(str(source) for source in sources),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if compiled.returncode:
            detail = (compiled.stderr or compiled.stdout).strip().splitlines()
            return [], "TypeScript compilation failed: " + (detail[-1] if detail else "unknown error")

        evaluator = temp / "evaluator.js"
        harness = temp / "bench.cjs"
        harness.write_text(
            "const { performance } = require('node:perf_hooks');\n"
            "const { evaluatePassword } = require(process.argv[2]);\n"
            "const rounds = Number(process.argv[3]); const iterations = Number(process.argv[4]);\n"
            "const seed = Number(process.argv[5]);\n"
            "const words = Array.from({length: iterations}, (_, i) => `Bench-${seed}-password${i % 31}!2026`);\n"
            "const samples = []; let checksum = 0;\n"
            "for (let r = 0; r < rounds; r++) { const start = performance.now();\n"
            "  for (const word of words) checksum += evaluatePassword(word).log10Guesses;\n"
            "  samples.push((performance.now() - start) / iterations); }\n"
            "console.log(JSON.stringify({samples, checksum}));\n",
            encoding="utf-8",
        )
        try:
            result = subprocess.run(
                [node, str(harness), str(evaluator), str(repeats), str(iterations), str(seed)],
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            return [], f"Node evaluator benchmark failed: {exc}"
        payload = json.loads(result.stdout)
        return [float(ms) / 1000 for ms in payload["samples"]], None


def _write_svg(path: Path, metrics: dict[str, dict], threshold_seconds: float) -> None:
    names = [name for name, entry in metrics.items() if entry.get("status") == "measured"]
    width, row_height, left, right, top = 920, 30, 250, 40, 50
    height = top + row_height * max(1, len(names)) + 35
    max_log = max((math.log10(1 + metrics[name]["median_ms"]) for name in names), default=1.0)
    plot_width = width - left - right
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        '<text x="24" y="27" font-family="sans-serif" font-size="18">M12 benchmark medians (log scale; ms)</text>',
    ]
    for index, name in enumerate(names):
        entry = metrics[name]
        y = top + index * row_height
        length = plot_width * math.log10(1 + entry["median_ms"]) / max_log if max_log else 0
        parts.append(f'<text x="{left - 10}" y="{y + 16}" text-anchor="end" font-family="sans-serif" font-size="12">{name}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{length:.1f}" height="18" rx="3" fill="#167d73"/>')
        parts.append(f'<text x="{left + length + 7:.1f}" y="{y + 14}" font-family="sans-serif" font-size="11">{entry["median_ms"]:.3f} ms  (IQR {entry["iqr_ms"]:.3f})</text>')
    parts.append(f'<text x="{left}" y="{height - 8}" font-family="sans-serif" font-size="11">N1 limit: {threshold_seconds * 1000:.0f} ms for count_len(ℓ=128)</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def run_benchmark(
    *, repeats: int = DEFAULT_REPEATS, seed: int = DEFAULT_SEED, output_dir: Path,
    phase: str = "after", extension_iterations: int = 100,
) -> dict:
    if repeats < 1:
        raise ValueError("repeats must be at least 1")
    output_dir.mkdir(parents=True, exist_ok=True)
    profile_dir = output_dir / "profiles"
    profile_dir.mkdir(parents=True, exist_ok=True)
    count_task = lambda: count_len(94, [26, 26, 10, 32], 128)
    classes = ["ab", "12"]
    policy_dfa = PolicyDFA([0, 1], 1, ["aa", "ab", "ba"], classes)
    dfa_dp = lambda: policy_dfa.count_dp(0, 128)
    dfa_auto = lambda: policy_dfa.count(0, 128, method="auto")
    dfa_matrix = lambda: policy_dfa.count_matrix(0, 128)
    expected_dfa_count = policy_dfa.count_unminimized(0, 128)
    if not (dfa_dp() == dfa_auto() == dfa_matrix() == expected_dfa_count):
        raise RuntimeError("DFA before/after methods disagree; refusing to publish benchmark results")

    build_items = [f"m12|{seed}|member|{index:05d}" for index in range(3000)]
    bloom_template = BloomFilter.for_capacity(len(build_items), 1_000_000, reserve_ratio=0)

    def bloom_build() -> BloomFilter:
        filt = BloomFilter(bloom_template.m_bits, bloom_template.k_hashes)
        filt.add_many(build_items)
        return filt

    bloom_filter = bloom_build()
    lookup_items = build_items[::3][:1000]

    def bloom_lookup() -> int:
        return sum(item in bloom_filter for item in lookup_items)

    train = [
        "password", "password1", "welcome", "letmein", "qwerty", "abc123",
        "matkhau", "vietnam2026", "hello123", "admin!", "correcthorsebattery",
    ] * 12
    model = MarkovModel.fit(train, order=2, alpha=0.1)
    estimator = MonteCarloGuessEstimator(model)

    def markov_mc() -> float:
        estimate = estimator.estimate("password1", n_samples=250, rng=random.Random(seed))
        return estimate.guess_number

    raw_profile_name = "dfa_auto_before.prof" if phase == "before" else "dfa_auto_after.prof"
    profile = _profile(dfa_auto, profile_dir / raw_profile_name)

    functions: dict[str, Callable[[], object]] = {
        "count_len_128": count_task,
        "dfa_dp_before_route": dfa_dp,
        "dfa_auto_route": dfa_auto,
        "dfa_matrix_reference": dfa_matrix,
        "bloom_build_3000": bloom_build,
        "bloom_lookup_1000": bloom_lookup,
        "markov_mc_250": markov_mc,
    }
    metrics: dict[str, dict] = {
        name: {"status": "measured", **summarize(measure(function, repeats))}
        for name, function in functions.items()
    }

    extension_samples, extension_reason = _extension_eval_samples(repeats, seed, extension_iterations)
    metrics["extension_evaluate_password"] = (
        {"status": "measured", **summarize(extension_samples), "iterations_per_sample": extension_iterations}
        if extension_samples
        else {"status": "skipped", "reason": extension_reason, "n": 0, "unit": "ms", "median_ms": None, "q1_ms": None, "q3_ms": None, "iqr_ms": None}
    )

    n1_seconds = metrics["count_len_128"]["max_ms"] / 1000
    n3_bloom = BloomFilter.for_capacity(DESIGN_N, DEFAULT_MAX_BYTES)
    n3_ok = n3_bloom.size_bytes <= DEFAULT_MAX_BYTES
    extension = metrics["extension_evaluate_password"]
    checks = {
        "N1_count_len_128_under_1_second": n1_seconds < 1.0,
        "N3_bloom_10m_within_20mb": n3_ok,
        "N3_extension_under_50ms": (
            extension["median_ms"] < 50.0 if extension["status"] == "measured" else None
        ),
    }
    comparison = {
        "same_policy_count": str(expected_dfa_count),
        "dfa_states_raw": policy_dfa.raw_num_states,
        "dfa_states_hopcroft": policy_dfa.num_states,
        "profiled_phase": phase,
        "profile": profile,
        "before_route": "DP over Hopcroft-minimized DFA (same behavior as previous auto heuristic at hi <= 256)",
        "after_route": "PolicyDFA.count(method='auto'), cost-selected between DP and sparse matrix exponentiation",
        "dp_median_ms": metrics["dfa_dp_before_route"]["median_ms"],
        "auto_median_ms": metrics["dfa_auto_route"]["median_ms"],
        "speedup_dp_over_auto": (
            metrics["dfa_dp_before_route"]["median_ms"] / metrics["dfa_auto_route"]["median_ms"]
            if metrics["dfa_auto_route"]["median_ms"] else None
        ),
    }
    result = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "repeats": repeats,
        "quantile_method": "linear interpolation on sorted sample (position=(n-1)*p)",
        "machine": machine_info(),
        "benchmarks": metrics,
        "optimization_comparison": comparison,
        "acceptance_checks": checks,
        "n3_bloom_design": {
            "design_items": DESIGN_N,
            "file_bytes": n3_bloom.size_bytes,
            "max_bytes": DEFAULT_MAX_BYTES,
            "within_budget": n3_ok,
        },
    }
    json_path = output_dir / "benchmark.json"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    _write_markdown(result, output_dir / "benchmark.md")
    _write_svg(output_dir / "benchmark.svg", metrics, 1.0)
    if phase == "after":
        _write_optimization_comparison(result, output_dir)
    return result


def _write_markdown(result: dict, path: Path) -> None:
    machine = result["machine"]
    lines = [
        "# M12 benchmark results",
        "",
        f"Generated (UTC): `{result['generated_at_utc']}`; seed `{result['seed']}`; R=`{result['repeats']}`.",
        "",
        f"Machine: {machine['cpu']} | {machine['logical_cpu_count']} logical CPUs | RAM {machine['ram_total_bytes']} bytes | {machine['os']} | Python {machine['python']} | Node {machine['node'] or 'not installed'}.",
        "",
        "Median and IQR use milliseconds; IQR = Q3 − Q1 (linear interpolation).",
        "",
        "| Benchmark | Status | n | Median ms | Q1 ms | Q3 ms | IQR ms | Max ms |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, entry in result["benchmarks"].items():
        if entry["status"] == "measured":
            lines.append(f"| `{name}` | measured | {entry['n']} | {entry['median_ms']:.4f} | {entry['q1_ms']:.4f} | {entry['q3_ms']:.4f} | {entry['iqr_ms']:.4f} | {entry['max_ms']:.4f} |")
        else:
            lines.append(f"| `{name}` | skipped | 0 | n/a | n/a | n/a | n/a | n/a |")
    lines.extend([
        "",
        "## N1/N3 checks",
        "",
        f"- N1 `count_len(94, [26,26,10,32], 128)` maximum sample: {result['benchmarks']['count_len_128']['max_ms']:.4f} ms — {'PASS' if result['acceptance_checks']['N1_count_len_128_under_1_second'] else 'FAIL'} (<1000 ms).",
        f"- N3 Bloom design: {result['n3_bloom_design']['file_bytes']:,} bytes / {result['n3_bloom_design']['max_bytes']:,} bytes — {'PASS' if result['acceptance_checks']['N3_bloom_10m_within_20mb'] else 'FAIL'}.",
        f"- N3 extension <50 ms: {('PASS' if result['acceptance_checks']['N3_extension_under_50ms'] else 'FAIL') if result['acceptance_checks']['N3_extension_under_50ms'] is not None else 'NOT MEASURED: ' + result['benchmarks']['extension_evaluate_password'].get('reason', 'unavailable')}.",
        "",
        f"Profile artifact: `{result['optimization_comparison']['profile']['file']}` (top cumulative entries are embedded in JSON).",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_optimization_comparison(result: dict, output_dir: Path) -> None:
    root = ROOT / "results" / "m12"
    before_path = root / "before" / "benchmark.json"
    before_result = None
    if before_path.is_file():
        try:
            before_result = json.loads(before_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            before_result = None
    after_metric = result["benchmarks"]["dfa_auto_route"]["median_ms"]
    baseline_metric = (
        before_result["benchmarks"]["dfa_auto_route"]["median_ms"]
        if before_result
        else result["benchmarks"]["dfa_dp_before_route"]["median_ms"]
    )
    comparison = {
        "policy": {"req": [0, 1], "r": 1, "bans": ["aa", "ab", "ba"], "classes": ["ab", "12"], "length_range": [0, 128]},
        "count": result["optimization_comparison"]["same_policy_count"],
        "dfa_states_raw": result["optimization_comparison"]["dfa_states_raw"],
        "dfa_states_after_hopcroft": result["optimization_comparison"]["dfa_states_hopcroft"],
        "baseline_source": str(before_path) if before_result else "explicit count_dp path (pre-cost-model auto behavior)",
        "before_median_ms": baseline_metric,
        "after_median_ms": after_metric,
        "speedup": baseline_metric / after_metric if after_metric else None,
        "before_profile": str(root / "before" / "profiles" / "dfa_auto_before.prof") if before_result else None,
        "after_profile": result["optimization_comparison"]["profile"]["file"],
        "interpretation": "The count is unchanged; the auto heuristic now selects sparse matrix exponentiation when its edge-aware cost estimate is lower than vector DP.",
    }
    (root / "optimization_comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    lines = [
        "# M12 optimization: DFA count path",
        "",
        "Policy counts were cross-checked before timing. The previous auto rule forced DP for `hi <= 256`; the revised estimate accounts for sparse edges and may choose matrix exponentiation at `hi=128` when measured/cost estimates favor it.",
        "",
        f"- Raw product states: {comparison['dfa_states_raw']}; after Hopcroft: {comparison['dfa_states_after_hopcroft']}.",
        f"- Same accepted count: `{comparison['count']}`.",
        f"- Before median: {baseline_metric:.4f} ms; after median: {after_metric:.4f} ms; speedup: {comparison['speedup']:.2f}×.",
        f"- cProfile artifacts: before `{comparison['before_profile'] or 'not captured in this run'}`; after `{comparison['after_profile']}`.",
        "",
        "Run `python experiments/benchmark.py --phase before --output-dir results/m12/before` on the parent revision and repeat with `--phase after --output-dir results/m12/after` to regenerate the before/after pair. The JSON files preserve per-repeat samples and machine configuration.",
    ]
    (root / "optimization_comparison.md").write_text("\n".join(lines), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS, help="R independent timing samples (default 30)")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--phase", choices=("before", "after"), default="after")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "m12" / "after")
    parser.add_argument("--quick", action="store_true", help="Use R=3 for a quick smoke run")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repeats = 3 if args.quick else args.repeats
    if repeats < 1:
        raise SystemExit("--repeats must be >= 1")
    result = run_benchmark(repeats=repeats, seed=args.seed, output_dir=args.output_dir, phase=args.phase)
    print(json.dumps({
        "output_dir": str(args.output_dir),
        "repeats": repeats,
        "n1_max_ms": result["benchmarks"]["count_len_128"]["max_ms"],
        "dfa_dp_median_ms": result["benchmarks"]["dfa_dp_before_route"]["median_ms"],
        "dfa_auto_median_ms": result["benchmarks"]["dfa_auto_route"]["median_ms"],
        "extension_status": result["benchmarks"]["extension_evaluate_password"]["status"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
