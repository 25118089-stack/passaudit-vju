#!/usr/bin/env python3
"""Offline Markov / local-heuristic / zxcvbn comparison (M5, N2).

The input must be a local password corpus. Exact passwords are never written to
CSV/JSON; records use stable row IDs and aggregate outputs only. A seeded,
hash-based partition ensures every occurrence of a password belongs to exactly
one split, preventing train/test leakage even when the source has duplicates.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

# Keep argparse's Vietnamese help usable in legacy Windows consoles.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.markov import MarkovModel
from core.monte_carlo import MonteCarloGuessEstimator

DEFAULT_DATA = ROOT / "data" / "raw" / "xato-net-10-million-passwords.txt"
DATE_RE = re.compile(r"(?:19|20)\d{2}|\d{1,2}[-/.]?\d{1,2}[-/.]?(?:19|20)?\d{2}")


def _average_ranks(values: list[float]) -> list[float]:
    ordered = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and values[ordered[j]] == values[ordered[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[ordered[k]] = rank
        i = j
    return ranks


def spearman_rho(left: list[float], right: list[float]) -> float:
    """Spearman rank correlation with average ranks for ties."""
    if len(left) != len(right) or len(left) < 2:
        raise ValueError("Spearman cần ít nhất hai cặp giá trị cùng độ dài")
    x, y = _average_ranks(left), _average_ranks(right)
    mx, my = mean(x), mean(y)
    numerator = sum((a - mx) * (b - my) for a, b in zip(x, y))
    denominator = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return numerator / denominator if denominator else 0.0


def _seed_bucket(password: str, seed: int) -> int:
    digest = hashlib.sha256(f"{seed}:".encode("ascii") + password.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % 10


def load_split(path: Path, seed: int, test_size: int, test_bucket: int = 0):
    """Stream input into deterministic train and unique test rows."""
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
            if _seed_bucket(password, seed) == test_bucket:
                fingerprint = hashlib.sha256(raw).digest()
                if fingerprint not in test_ids and len(test) < test_size:
                    test_ids.add(fingerprint)
                    test.append(password)
            else:
                train.append(password)
    return train, test, skipped


def _entropy_bits(password: str) -> float:
    """Uniform-policy upper bound from character classes present in a string."""
    if not password:
        return 0.0
    pool_size = 0
    if any(ch.islower() for ch in password):
        pool_size += 26
    if any(ch.isupper() for ch in password):
        pool_size += 26
    if any(ch.isdigit() for ch in password):
        pool_size += 10
    symbols = {ch for ch in password if not ch.isalnum()}
    if symbols:
        # ASCII punctuation plus space; count observed non-ASCII symbols too.
        pool_size += max(33, len(symbols))
    return len(password) * math.log2(max(1, pool_size))


def _local_heuristic_log10(password: str) -> float:
    """Small transparent baseline, not a replacement for a trained guesser."""
    if not password:
        return 0.0
    alphabet = set()
    for char in password:
        if char.islower():
            alphabet.update("abcdefghijklmnopqrstuvwxyz")
        elif char.isupper():
            alphabet.update("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        elif char.isdigit():
            alphabet.update("0123456789")
        else:
            alphabet.update("!@#$%^&*()-_=+[]{};:,.?/\\|~`'\"<> ")
    charset_log = len(password) * math.log10(max(1, len(alphabet)))
    candidates = [charset_log]
    lowered = password.lower()
    if lowered.isalpha():
        candidates.append(math.log10(100_000) + max(0, len(password) - 4) * 0.35)
    if re.fullmatch(r"(.)\1+", password):
        candidates.append(math.log10(10 + len(password)))
    if re.fullmatch(r"(?:0123|1234|2345|3456|4567|5678|6789|9876|8765)+", password):
        candidates.append(math.log10(100 + len(password)))
    if DATE_RE.search(password):
        candidates.append(math.log10(100_000))
    return max(0.0, min(candidates))


def _category(password: str) -> str:
    symbols = sum(not ch.isalnum() for ch in password)
    if DATE_RE.search(password) or (re.search(r"[A-Za-z]{3,}", password) and re.search(r"\d{2,}", password)):
        return "date_or_name_structure"
    if len(password) <= 8 and symbols > 0:
        return "short_unusual"
    if password and symbols / len(password) >= 0.35:
        return "special_symbol_heavy"
    return "other"


def _safe_float(value):
    return value if math.isfinite(value) else None


def evaluate(args) -> dict:
    try:
        from zxcvbn import zxcvbn
    except ImportError as exc:
        raise RuntimeError("Thiếu zxcvbn; cài đối chứng bằng `python -m pip install zxcvbn`.") from exc
    if not args.input.is_file():
        raise FileNotFoundError(f"Không tìm thấy corpus: {args.input}")

    train, test, skipped = load_split(args.input, args.seed, args.test_size, args.test_bucket)
    if len(test) < args.test_size:
        raise RuntimeError(
            f"Chỉ tách được {len(test):,} mật khẩu test duy nhất, cần {args.test_size:,}. "
            "Chọn corpus lớn hơn hoặc giảm --test-size."
        )
    test = test[:args.test_size]
    if not train:
        raise RuntimeError("Tập train rỗng sau khi tách")

    model = MarkovModel.fit(train, order=args.order, alpha=args.alpha)
    if args.model_out:
        model.save(args.model_out)
    estimator = MonteCarloGuessEstimator(model)
    known_test = [password for password in test if all(ch in model.alphabet for ch in password)]
    if len(known_test) < 2:
        raise RuntimeError("Tập test có dưới hai mật khẩu thuộc alphabet đã học; không thể tính tương quan Markov")
    markov = estimator.estimate_many(known_test, n_samples=args.samples, rng=random.Random(args.seed))

    rows = []
    zxcvbn_error_count = 0
    for index, password in enumerate(test, start=1):
        try:
            z_result = zxcvbn(password)
            z_guesses = max(1.0, float(z_result["guesses"]))
        except Exception as exc:  # malformed/unusual strings should not abort a corpus run
            z_guesses = 1.0
            z_error = type(exc).__name__
            zxcvbn_error_count += 1
        else:
            z_error = ""
        estimate = markov.get(password)
        markov_log10 = estimate.log10_guesses if estimate is not None else None
        heuristic = _local_heuristic_log10(password)
        z_log10 = math.log10(z_guesses)
        entropy = _entropy_bits(password)
        rows.append({
            "case_id": f"case-{index:06d}",
            "length": len(password),
            "category": _category(password),
            "entropy_bits": entropy,
            "markov_guess_number": _safe_float(estimate.guess_number) if estimate else None,
            "markov_log10_guesses": _safe_float(markov_log10) if markov_log10 is not None else None,
            "markov_variance": _safe_float(estimate.variance) if estimate else None,
            "markov_std_err": _safe_float(estimate.std_err) if estimate else None,
            "markov_ci_95_low": _safe_float(estimate.ci_95_low) if estimate else None,
            "markov_ci_95_high": _safe_float(estimate.ci_95_high) if estimate else None,
            "markov_n_samples": estimate.n_samples if estimate else None,
            "heuristic_log10_guesses": heuristic,
            "zxcvbn_guesses": z_guesses,
            "zxcvbn_log10_guesses": z_log10,
            "zxcvbn_error": z_error,
            "markov_zxcvbn_abs_delta": abs(markov_log10 - z_log10) if markov_log10 is not None and math.isfinite(markov_log10) else None,
            "heuristic_zxcvbn_abs_delta": abs(heuristic - z_log10),
        })
        if index % 10_000 == 0:
            print(f"Đã đánh giá {index:,}/{len(test):,} mật khẩu; lỗi zxcvbn: {zxcvbn_error_count:,}")

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "eval_strength.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    covered_rows = [row for row in rows if row["markov_log10_guesses"] is not None]
    markov_rho = spearman_rho(
        [row["markov_log10_guesses"] for row in covered_rows],
        [row["zxcvbn_log10_guesses"] for row in covered_rows],
    )
    heuristic_rho = spearman_rho(
        [row["heuristic_log10_guesses"] for row in rows],
        [row["zxcvbn_log10_guesses"] for row in rows],
    )
    by_category = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)
    discrepancy_analysis = {}
    for category in ("short_unusual", "date_or_name_structure", "special_symbol_heavy", "other"):
        group = by_category[category]
        discrepancy_analysis[category] = {
            "count": len(group),
            "mean_abs_markov_vs_zxcvbn_log10": mean([r["markov_zxcvbn_abs_delta"] for r in group if r["markov_zxcvbn_abs_delta"] is not None]) if any(r["markov_zxcvbn_abs_delta"] is not None for r in group) else None,
            "mean_abs_heuristic_vs_zxcvbn_log10": mean([r["heuristic_zxcvbn_abs_delta"] for r in group]) if group else None,
            "interpretation": {
                "short_unusual": "Mật khẩu ngắn, ít giống mẫu phổ biến; mô hình/người chấm có thể bất đồng mạnh khi corpus chưa bao phủ ký tự hiếm.",
                "date_or_name_structure": "Tên/từ kèm cụm số hoặc ngày tháng: zxcvbn có thể nhận ra nhiều cấu trúc mà n-gram ký tự biểu diễn khác.",
                "special_symbol_heavy": "Nhiều ký hiệu: heuristic dựa trên kích thước alphabet dễ đánh giá cao hơn mô hình tần suất.",
                "other": "Nhóm đối chứng còn lại; dùng để nhận diện độ lệch không thuộc ba kiểu đã định nghĩa.",
            }[category],
        }

    markov_discrepancies = sorted(
        (row for row in rows if row["markov_zxcvbn_abs_delta"] is not None),
        key=lambda row: row["markov_zxcvbn_abs_delta"], reverse=True,
    )[:args.top]
    heuristic_discrepancies = sorted(
        rows, key=lambda row: row["heuristic_zxcvbn_abs_delta"], reverse=True,
    )[:args.top]
    curve = []
    bins: dict[int, list[dict]] = defaultdict(list)
    for row in rows:
        bins[int(row["entropy_bits"] // 5) * 5].append(row)
    for entropy_bin, group in sorted(bins.items()):
        values = [r["markov_log10_guesses"] for r in group if r["markov_log10_guesses"] is not None]
        curve.append({
            "entropy_bin_bits": entropy_bin,
            "count": len(group),
            "mean_markov_log10_guesses": mean(values) if values else None,
            "ideal_uniform_log10_guesses": (entropy_bin + 2.5) * math.log10(2),
            "mean_zxcvbn_log10_guesses": mean([r["zxcvbn_log10_guesses"] for r in group]),
        })

    report = {
        "seed": args.seed,
        "input": str(args.input),
        "split": {"method": "sha256(seed || password) mod 10", "test_bucket": args.test_bucket, "train_rows": len(train), "test_unique_passwords": len(test), "invalid_utf8_skipped": skipped},
        "model": {"order": args.order, "alpha": args.alpha, "alphabet_size": len(model.alphabet), "mc_samples_per_target": args.samples},
        "markov_coverage": {"scored": len(known_test), "out_of_vocabulary": len(test) - len(known_test), "fraction": len(known_test) / len(test)},
        "zxcvbn_error_count": zxcvbn_error_count,
        "spearman_rho": {"markov_vs_zxcvbn": markov_rho, "local_heuristic_vs_zxcvbn": heuristic_rho},
        "discrepancy_groups": discrepancy_analysis,
        "top_discrepancies": {
            "markov_vs_zxcvbn": markov_discrepancies,
            "heuristic_vs_zxcvbn": heuristic_discrepancies,
        },
        "guess_curve": curve,
        "privacy": "Plaintext passwords are not included in output; case_id is a per-run row index.",
        "outputs": {"csv": str(csv_path)},
    }
    json_path = output_dir / "eval_strength.json"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    report["outputs"]["json"] = str(json_path)

    if not args.no_plot:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
        except ImportError:
            report["plot_note"] = "matplotlib chưa cài; CSV/JSON vẫn có guess_curve. Cài matplotlib để xuất PNG."
        else:
            plot_path = output_dir / "guess_vs_entropy.png"
            usable = [point for point in curve if point["mean_markov_log10_guesses"] is not None]
            plt.figure(figsize=(9, 5.5))
            plt.plot([p["entropy_bin_bits"] + 2.5 for p in usable], [p["mean_markov_log10_guesses"] for p in usable], marker="o", label="Markov + Monte Carlo")
            plt.plot([p["entropy_bin_bits"] + 2.5 for p in usable], [p["mean_zxcvbn_log10_guesses"] for p in usable], marker=".", label="zxcvbn")
            plt.plot([p["entropy_bin_bits"] + 2.5 for p in usable], [p["ideal_uniform_log10_guesses"] for p in usable], linestyle="--", label="Lý tưởng đều: log10(2^H)")
            plt.xlabel("Entropy lý thuyết theo character classes (bit)")
            plt.ylabel("log10 số lần đoán")
            plt.title("Guesswork vs entropy lý thuyết")
            plt.grid(True, alpha=0.25)
            plt.legend()
            plt.tight_layout()
            plt.savefig(plot_path, dpi=160)
            plt.close()
            report["outputs"]["plot"] = str(plot_path)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"spearman_rho": report["spearman_rho"], "train": len(train), "test": len(test), "outputs": report["outputs"], "discrepancy_groups": {k: v["count"] for k, v in discrepancy_analysis.items()}}, ensure_ascii=False, indent=2))
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATA, help="Corpus mật khẩu local (UTF-8; không upload dữ liệu)")
    parser.add_argument("--test-size", type=int, default=100_000, help="Số mật khẩu test duy nhất, tối thiểu N2 là 100000")
    parser.add_argument("--test-bucket", type=int, default=0, choices=range(10), help="Bucket test 0..9 trong phép chia hash 90/10")
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument("--order", type=int, default=2)
    parser.add_argument("--alpha", type=float, default=0.1)
    parser.add_argument("--samples", type=int, default=2000, help="Số mẫu Monte Carlo dùng chung cho mỗi tập test")
    parser.add_argument("--top", type=int, default=100)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "m5")
    parser.add_argument("--model-out", type=Path, default=None, help="Tùy chọn lưu model Markov JSON")
    parser.add_argument("--no-plot", action="store_true", help="Không xuất PNG; guess curve vẫn có trong JSON")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.test_size < 100_000:
        raise SystemExit("N2 yêu cầu --test-size >= 100000")
    if args.samples < 2 or args.top < 0:
        raise SystemExit("--samples phải >= 2 và --top phải >= 0")
    try:
        evaluate(args)
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
