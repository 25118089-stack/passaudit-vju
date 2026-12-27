#!/usr/bin/env python3
"""Compare Markov, PCFG (Weir et al., 2009), and zxcvbn guess curves offline.

Uses the exact hash-based train/test splitter, corpus and default seed from M5.
Only per-case IDs and aggregate/rank estimates are written; plaintext passwords
are never copied to outputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any, Callable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.markov import MarkovModel
from core.pcfg import PCFGModel
from core.monte_carlo import MonteCarloGuessEstimator

DEFAULT_DATA = ROOT / "data" / "raw" / "xato-net-10-million-passwords.txt"


def load_split(path: Path, seed: int, test_size: int, test_bucket: int = 0) -> tuple[list[str], list[str], int]:
    """Use M5's exact SHA-256 bucket split, without importing its experiment module."""
    train: list[str] = []
    test: list[str] = []
    test_ids: set[bytes] = set()
    skipped = 0
    with path.open("rb") as handle:
        for raw in handle:
            raw = raw.rstrip(b"\r\n")
            if not raw:
                continue
            try:
                password = raw.decode("utf-8")
            except UnicodeDecodeError:
                skipped += 1
                continue
            digest = hashlib.sha256(f"{seed}:".encode("ascii") + password.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:8], "big") % 10
            if bucket == test_bucket:
                fingerprint = hashlib.sha256(raw).digest()
                if fingerprint not in test_ids and len(test) < test_size:
                    test_ids.add(fingerprint)
                    test.append(password)
            else:
                train.append(password)
    return train, test, skipped


def _log10_integer(value: int | float) -> float:
    if isinstance(value, int):
        if value <= 0:
            return 0.0
        bits = value.bit_length()
        if bits <= 53:
            return math.log10(value)
        top = value >> (bits - 53)
        return math.log10(top) + (bits - 53) * math.log10(2.0)
    return math.log10(max(1.0, value))


def _finite_or_none(value: float | None) -> float | None:
    return value if value is not None and math.isfinite(value) else None


def _write_svg_curve(path: Path, curve: list[dict[str, Any]]) -> None:
    width, height = 900, 520
    left, right, top, bottom = 82, 24, 28, 72
    plot_width, plot_height = width - left - right, height - top - bottom
    max_exponent = max((point["log10_guess_limit"] for point in curve), default=0)
    x_span = max(1, max_exponent)
    colors = {"markov": "#087e72", "pcfg": "#f08b4c", "zxcvbn": "#5376b8"}
    labels = {"markov": "Markov + Monte Carlo", "pcfg": "PCFG + Monte Carlo", "zxcvbn": "zxcvbn"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="450" y="20" text-anchor="middle" font-family="sans-serif" font-size="16">Guess curve: Markov, PCFG, zxcvbn</text>']
    for tick in range(0, 101, 20):
        y = top + plot_height * (100 - tick) / 100
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e5e9e6"/>')
        parts.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11" fill="#61716a">{tick}%</text>')
    parts.extend([f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}" stroke="#75817e"/>',
                  f'<line x1="{left}" y1="{height-bottom}" x2="{width-right}" y2="{height-bottom}" stroke="#75817e"/>'])
    x_step = max(1, math.ceil(x_span / 10))
    x_ticks = list(range(0, max_exponent + 1, x_step))
    if max_exponent not in x_ticks:
        x_ticks.append(max_exponent)
    for tick in x_ticks:
        x = left + plot_width * tick / x_span
        parts.append(f'<text x="{x:.1f}" y="{height-bottom+22}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#61716a">10^{tick}</text>')
    for model_index, (model, color) in enumerate(colors.items()):
        coords = []
        for point in curve:
            percentage = point[f"{model}_cracked_percent"]
            if percentage is None:
                continue
            x = left + plot_width * point["log10_guess_limit"] / x_span
            y = top + plot_height * (100 - percentage) / 100
            coords.append(f"{x:.1f},{y:.1f}")
        if coords:
            parts.append(f'<polyline points="{" ".join(coords)}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round"/>')
        legend_x = left + 12 + model_index * 220
        parts.append(f'<line x1="{legend_x}" y1="{height-25}" x2="{legend_x+25}" y2="{height-25}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x+32}" y="{height-21}" font-family="sans-serif" font-size="12" fill="#34463f">{labels[model]}</text>')
    parts.append(f'<text x="{left + plot_width/2:.1f}" y="{height-2}" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#34463f">Giới hạn số lần đoán</text>')
    parts.append(f'<text x="18" y="{top + plot_height/2:.1f}" transform="rotate(-90 18 {top + plot_height/2:.1f})" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#34463f">Mật khẩu đã đoán (%)</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def build_guess_curve(rows: list[dict[str, Any]], max_exponent: int) -> list[dict[str, Any]]:
    scored_by_model = {
        model: [row[f"{model}_log10_guesses"] for row in rows if row[f"{model}_log10_guesses"] is not None]
        for model in ("markov", "pcfg", "zxcvbn")
    }
    curves = []
    for exponent in range(max_exponent + 1):
        point: dict[str, Any] = {"log10_guess_limit": exponent, "guess_limit": f"10^{exponent}"}
        for model, scored in scored_by_model.items():
            cracked = sum(value <= exponent for value in scored)
            point[f"{model}_scored"] = len(scored)
            point[f"{model}_cracked"] = cracked
            point[f"{model}_cracked_percent"] = 100.0 * cracked / len(scored) if scored else None
        curves.append(point)
    return curves


def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    if not args.input.is_file():
        raise FileNotFoundError(f"Không tìm thấy corpus: {args.input}")
    train, test, skipped = load_split(args.input, args.seed, args.test_size, args.test_bucket)
    if len(test) < args.test_size:
        raise RuntimeError(f"Tách được {len(test):,}/{args.test_size:,} mẫu test duy nhất; hãy chọn corpus lớn hơn hoặc giảm --test-size.")
    if not train:
        raise RuntimeError("Tập train rỗng sau khi tách")

    markov_model = MarkovModel.fit(train, order=args.order, alpha=args.markov_alpha)
    pcfg_model = PCFGModel.fit(train, alpha=args.pcfg_alpha)
    common_test = [password for password in test if all(char in markov_model.alphabet for char in password)]
    if not common_test:
        raise RuntimeError("Không có mật khẩu test nằm trong alphabet Markov đã học")

    rng_markov = random.Random(args.seed)
    rng_pcfg = random.Random(args.seed)
    markov_estimates = MonteCarloGuessEstimator(markov_model).estimate_many(common_test, n_samples=args.samples, rng=rng_markov)
    pcfg_estimates = MonteCarloGuessEstimator(pcfg_model).estimate_many(common_test, n_samples=args.samples, rng=rng_pcfg)

    zxcvbn_fn: Callable[[str], Any] | None = None
    if not args.no_zxcvbn:
        try:
            from zxcvbn import zxcvbn  # type: ignore[import-untyped]
        except ImportError as exc:
            raise RuntimeError("Thiếu zxcvbn; cài đối chứng bằng `python -m pip install zxcvbn` hoặc dùng --no-zxcvbn.") from exc
        zxcvbn_fn = zxcvbn

    rows: list[dict[str, Any]] = []
    zxcvbn_errors = 0
    for index, password in enumerate(common_test, start=1):
        z_log10: float | None = None
        z_error = ""
        if zxcvbn_fn is not None:
            try:
                z_result = zxcvbn_fn(password)
                z_log10 = _log10_integer(z_result["guesses"])
            except Exception as exc:  # malformed passwords must not abort the corpus run
                z_error = type(exc).__name__
                zxcvbn_errors += 1
        rows.append({
            "case_id": f"case-{index:06d}",
            "length": len(password),
            "markov_log10_guesses": _finite_or_none(markov_estimates[password].log10_guesses),
            "pcfg_log10_guesses": _finite_or_none(pcfg_estimates[password].log10_guesses),
            "zxcvbn_log10_guesses": _finite_or_none(z_log10),
            "zxcvbn_error": z_error,
        })
        if index % 10_000 == 0:
            print(f"Đã chấm {index:,}/{len(common_test):,} mẫu chung…")

    curve = build_guess_curve(rows, args.max_exponent)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    case_csv = args.output_dir / "markov_pcfg_cases.csv"
    with case_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    curve_csv = args.output_dir / "markov_pcfg_guess_curve.csv"
    with curve_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(curve[0]))
        writer.writeheader()
        writer.writerows(curve)

    report: dict[str, Any] = {
        "method": "PCFG password structure inspired by Weir et al. (2009)",
        "seed": args.seed,
        "input": str(args.input),
        "split": {"method": "sha256(seed || password) mod 10 (same splitter as M5)", "test_bucket": args.test_bucket,
                  "train_rows": len(train), "test_unique_passwords": len(test), "common_scored_passwords": len(common_test),
                  "markov_out_of_vocabulary": len(test) - len(common_test), "invalid_utf8_skipped": skipped},
        "models": {"markov_order": args.order, "markov_alpha": args.markov_alpha, "pcfg_alpha": args.pcfg_alpha,
                   "pcfg_length_prior": "geometric", "monte_carlo_samples_per_target": args.samples},
        "zxcvbn_error_count": zxcvbn_errors,
        "guess_curve": curve,
        "privacy": "Plaintext passwords are never included in the exported CSV/JSON; only row IDs and aggregate estimates are written.",
        "outputs": {"cases_csv": str(case_csv), "curve_csv": str(curve_csv)},
    }
    json_path = args.output_dir / "markov_pcfg_comparison.json"
    if not args.no_plot:
        svg_path = args.output_dir / "markov_pcfg_guess_curve.svg"
        _write_svg_curve(svg_path, curve)
        report["outputs"]["plot_svg"] = str(svg_path)
        try:
            import matplotlib  # type: ignore[import-not-found]
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt  # type: ignore[import-not-found]
        except ImportError:
            report["plot_note"] = "matplotlib chưa cài; SVG và CSV/JSON đã được xuất, chỉ thiếu PNG."
        else:
            usable_models = [name for name in ("markov", "pcfg", "zxcvbn") if any(p[f"{name}_cracked_percent"] is not None for p in curve)]
            figure, axis = plt.subplots(figsize=(9, 5.5))
            labels = {"markov": "Markov + Monte Carlo", "pcfg": "PCFG + Monte Carlo", "zxcvbn": "zxcvbn"}
            for name in usable_models:
                points = [point for point in curve if point[f"{name}_cracked_percent"] is not None]
                axis.plot([point["log10_guess_limit"] for point in points], [point[f"{name}_cracked_percent"] for point in points], marker="o", label=labels[name])
            axis.set_xlabel("Giới hạn đoán: 10^k lần")
            axis.set_ylabel("Mật khẩu đã đoán (%)")
            axis.set_title("Đường cong đoán: Markov, PCFG và zxcvbn")
            axis.set_ylim(0, 100)
            axis.grid(True, alpha=0.25)
            axis.legend()
            figure.tight_layout()
            png_path = args.output_dir / "markov_pcfg_guess_curve.png"
            figure.savefig(png_path, dpi=160)
            plt.close(figure)
            report["outputs"]["plot_png"] = str(png_path)

    report["outputs"]["json"] = str(json_path)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print("\nTỷ lệ đã đoán theo ngưỡng số lần đoán:")
    for point in curve:
        cells = [f"{name}={point[f'{name}_cracked_percent']:.2f}%" if point[f"{name}_cracked_percent"] is not None else f"{name}=N/A" for name in ("markov", "pcfg", "zxcvbn")]
        print(f"  {point['guess_limit']:>6}: " + " | ".join(cells))
    print(json.dumps({"scored": len(common_test), "outputs": report["outputs"]}, ensure_ascii=False, indent=2))
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATA, help="Corpus local UTF-8 (M5 mặc định)")
    parser.add_argument("--test-size", type=int, default=100_000, help="Số mật khẩu test duy nhất; cùng cách chia hash với M5")
    parser.add_argument("--test-bucket", type=int, default=0, choices=range(10))
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument("--order", type=int, default=2, help="Bậc Markov, giống M5")
    parser.add_argument("--markov-alpha", type=float, default=0.1)
    parser.add_argument("--pcfg-alpha", type=float, default=0.1)
    parser.add_argument("--samples", type=int, default=2000, help="Mẫu Monte Carlo cho mỗi mô hình")
    parser.add_argument("--max-exponent", type=int, default=20, help="Vẽ các ngưỡng 10^0..10^k")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "m10")
    parser.add_argument("--no-plot", action="store_true", help="Bỏ PNG/SVG, vẫn xuất CSV/JSON")
    parser.add_argument("--no-zxcvbn", action="store_true", help="Bỏ đối chứng zxcvbn nếu package chưa cài")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.test_size < 1 or args.samples < 2 or args.max_exponent < 0:
        raise SystemExit("Cần test-size >= 1, samples >= 2 và max-exponent >= 0")
    if args.order < 0 or args.markov_alpha <= 0 or args.pcfg_alpha <= 0:
        raise SystemExit("order phải >= 0 và alpha phải dương")
    try:
        evaluate(args)
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
