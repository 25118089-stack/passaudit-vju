#!/usr/bin/env python3
"""Xây dựng và kiểm chứng bộ lọc Bloom PAFL (M4: F6, T4, N3).

Ba chế độ:

1. ``--demo-check`` (kiểm chứng N3 đầy đủ, tái lập bằng seed cố định):
   - 10.000.000 thành viên synthetic tất định: ``pafl|{seed}|member|{i:08d}``;
   - 2.000.000 phần tử không thuộc tập: ``pafl|{seed}|nonmember|{i:08d}``
     (tách rời theo cấu trúc, không cần lưu tập thành viên trong RAM);
   - xuất ``data/raw/bloom.bin`` (≤ 20 MB), đọc lại từ đĩa, kiểm tra 0 âm tính
     giả trên mẫu thành viên, đo FPR trên tập non-member và so với lý thuyết
     bằng kiểm định z (ngưỡng ``|z| ≤ 4``).
2. ``--synthetic N``: cùng bộ sinh synthetic với N thành viên tùy chọn.
3. ``--input PATH``: đọc danh sách mật khẩu công khai (mỗi dòng một mật khẩu
   dạng **byte thô**, cắt ``\\r\\n``, bỏ dòng rỗng) và xây bộ lọc. Tập non-member
   mặc định sinh synthetic và được **xác minh vắng mặt** bằng cách quét toàn bộ
   file thành viên (loại mọi va chạm trước khi đo FPR).

Ví dụ::

    python experiments/build_bloom.py --demo-check
    python experiments/build_bloom.py --input data/raw/rockyou.txt \\
        --output data/raw/bloom.bin --negatives 1000000 \\
        --report data/raw/bloom_rockyou_report.json --strict

Ghi chú:
- ``--input`` băm **byte thô** của từng dòng (không giải mã/không chuẩn hoá),
  nên file latin-1/CP1252 (như RockYou) không bị lỗi; với file UTF-8, byte thô
  trùng với UTF-8 encode của chuỗi mà extension dùng. Mật khẩu ASCII (tuyệt
  đại đa số) khớp chính xác giữa Python và JS/TS.
- Với ``--input``, ``n_items`` là số dòng không rỗng đã thêm (gồm cả trùng
  lặp nếu file có dòng trùng). Nếu file có trùng lặp, FPR lý thuyết tính theo
  ``n_items`` là ước lượng bảo thủ (cao hơn thực tế).
- Dữ liệu thô và ``*.bin`` nằm trong ``data/raw/`` (đã gitignore); không commit.
- Mã thoát: 0 nếu đạt (hoặc không bật ``--strict``); 1 nếu có kiểm tra thất
  bại với ``--strict``/``--demo-check``; 2 nếu tham số/dữ liệu vào không hợp lệ.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.bloom import (  # noqa: E402
    DEFAULT_MAX_BYTES,
    DEFAULT_RESERVE_RATIO,
    FORMAT_VERSION,
    HASH_SHA256_DOUBLE,
    HEADER_SIZE,
    BloomFilter,
    optimal_params,
    theoretical_fpr,
)

# ---------------------------------------------------------------------------
# Hằng số mặc định (N3)
# ---------------------------------------------------------------------------

SYNTHETIC_SEED = 20261228
DEMO_MEMBERS = 10_000_000
DEMO_NEGATIVES = 2_000_000
DEMO_MEMBER_SAMPLE = 200_000
DEFAULT_NEGATIVES = 1_000_000
DEFAULT_MEMBER_SAMPLE = 100_000
FPR_SIGMA_TOLERANCE = 4.0
Z_95 = 1.959963984540054

DEFAULT_OUTPUT = ROOT / "data" / "raw" / "bloom.bin"
DEFAULT_DEMO_REPORT = ROOT / "data" / "raw" / "bloom_demo_report.json"

_T0 = time.perf_counter()


# ---------------------------------------------------------------------------
# Sinh dữ liệu synthetic tất định (hàm của seed + vai trò + chỉ số)
# ---------------------------------------------------------------------------

def synthetic_member(seed: int, index: int) -> bytes:
    """Mật khẩu thành viên synthetic thứ ``index`` (byte ASCII, tất định)."""
    return f"pafl|{seed}|member|{index:08d}".encode("ascii")


def synthetic_nonmember(seed: int, index: int) -> bytes:
    """Mật khẩu không thuộc tập synthetic thứ ``index`` (tiền tố tách rời ``nonmember``)."""
    return f"pafl|{seed}|nonmember|{index:08d}".encode("ascii")


def _generated_negative_index(line: bytes, seed: int, count: int) -> int | None:
    """Nếu ``line`` đúng bằng ``synthetic_nonmember(seed, i)`` với ``i < count``, trả ``i``."""
    if count <= 0:
        return None
    prefix = f"pafl|{seed}|nonmember|".encode("ascii")
    if not line.startswith(prefix):
        return None
    digits = line[len(prefix):]
    if len(digits) < 8 or not digits.isdigit():
        return None
    index = int(digits)
    if index < count and digits == f"{index:08d}".encode("ascii"):
        return index
    return None


def _synthetic_member_index(line: bytes, seed: int, count: int) -> int | None:
    """Nếu ``line`` đúng bằng ``synthetic_member(seed, i)`` với ``i < count``, trả ``i``."""
    if count <= 0:
        return None
    prefix = f"pafl|{seed}|member|".encode("ascii")
    if not line.startswith(prefix):
        return None
    digits = line[len(prefix):]
    if len(digits) < 8 or not digits.isdigit():
        return None
    index = int(digits)
    if index < count and digits == f"{index:08d}".encode("ascii"):
        return index
    return None


# ---------------------------------------------------------------------------
# Đọc file mật khẩu (byte thô)
# ---------------------------------------------------------------------------

def iter_password_file(path: str | Path, *, limit: int | None = None):
    """Sinh lần lượt từng mật khẩu (bytes) từ file: cắt ``\\r\\n``, bỏ dòng rỗng."""
    remaining = limit
    with open(path, "rb") as fh:
        for raw in fh:
            line = raw.rstrip(b"\r\n")
            if not line:
                continue
            yield line
            if remaining is not None:
                remaining -= 1
                if remaining == 0:
                    break


def _read_negatives_file(path: str | Path) -> list[bytes]:
    """Đọc file non-member (bytes, bỏ dòng rỗng, loại trùng giữ thứ tự)."""
    seen: set[bytes] = set()
    out: list[bytes] = []
    for line in iter_password_file(path):
        if line not in seen:
            seen.add(line)
            out.append(line)
    return out


def _sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Thống kê
# ---------------------------------------------------------------------------

def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Khoảng tin cậy Wilson cho tỉ lệ ``successes / trials`` (mặc định 95%)."""
    if trials <= 0:
        raise ValueError("trials phải > 0")
    p_hat = successes / trials
    z2 = z * z
    denom = 1.0 + z2 / trials
    center = (p_hat + z2 / (2.0 * trials)) / denom
    margin = z * math.sqrt(p_hat * (1.0 - p_hat) / trials + z2 / (4.0 * trials * trials)) / denom
    lo = 0.0 if successes == 0 else max(0.0, center - margin)
    hi = 1.0 if successes == trials else min(1.0, center + margin)
    return lo, hi


def _sample_indices(n: int, k: int, seed: int) -> list[int]:
    """Chọn ``k`` chỉ số phân biệt trong ``[0, n)`` tất định theo ``seed`` (đã sắp xếp)."""
    if k <= 0 or n <= 0:
        return []
    rng = random.Random((seed * 1_000_003) ^ 0xB100D5)
    return sorted(rng.sample(range(n), min(k, n)))


def _write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:  # pragma: no cover
            pass
        raise


def _ascii(text: object) -> str:
    """Chuỗi an toàn cho console Windows cp1252."""
    return str(text).encode("ascii", "backslashreplace").decode("ascii")


# ---------------------------------------------------------------------------
# Hàm chính
# ---------------------------------------------------------------------------

def run_build(
    *,
    input_path: str | Path | None = None,
    synthetic_count: int | None = None,
    output_path: str | Path = DEFAULT_OUTPUT,
    report_path: str | Path | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    reserve_ratio: float = DEFAULT_RESERVE_RATIO,
    negatives: int | None = None,
    negatives_file: str | Path | None = None,
    member_sample: int | None = None,
    seed: int = SYNTHETIC_SEED,
    limit: int | None = None,
    demo_check: bool = False,
    verbose: bool = True,
) -> dict:
    """Xây bộ lọc, lưu file PAFL, kiểm chứng và (tuỳ chọn) ghi báo cáo JSON.

    Trả về dict báo cáo (cùng nội dung ghi ra ``report_path`` nếu có).
    """
    started = time.perf_counter()

    # ---- Kiểm tra tham số -------------------------------------------------
    if demo_check and input_path is None and synthetic_count is None:
        synthetic_count = DEMO_MEMBERS
    if (input_path is None) == (synthetic_count is None):
        raise ValueError("Cần cung cấp đúng một trong input_path hoặc synthetic_count")
    if synthetic_count is not None:
        if isinstance(synthetic_count, bool) or not isinstance(synthetic_count, int) or synthetic_count < 1:
            raise ValueError("synthetic_count phải là số nguyên ≥ 1")
        if limit is not None:
            raise ValueError("limit chỉ dùng với input_path")
        if negatives_file is not None and demo_check:
            raise ValueError("--negatives-file không dùng với --demo-check")
    if input_path is not None:
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
            raise ValueError("limit phải là số nguyên ≥ 1 hoặc None")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed phải là số nguyên không âm")
    if negatives is None:
        negatives = DEMO_NEGATIVES if demo_check else DEFAULT_NEGATIVES
    if isinstance(negatives, bool) or not isinstance(negatives, int) or negatives < 0:
        raise ValueError("negatives phải là số nguyên ≥ 0")
    if member_sample is None:
        member_sample = DEMO_MEMBER_SAMPLE if demo_check else DEFAULT_MEMBER_SAMPLE
    if isinstance(member_sample, bool) or not isinstance(member_sample, int) or member_sample < 0:
        raise ValueError("member_sample phải là số nguyên ≥ 0")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes phải là số nguyên ≥ 1")
    if demo_check and member_sample < 1:
        raise ValueError("--demo-check cần member_sample ≥ 1")
    if demo_check and negatives < 1 and negatives_file is None:
        raise ValueError("--demo-check cần negatives ≥ 1")

    output_path = Path(output_path)
    report_path = Path(report_path) if report_path is not None else None
    resolved_negatives_file = Path(negatives_file) if negatives_file is not None else None

    # ---- Bước 1: nguồn thành viên + tập non-member ------------------------
    source_info: dict
    collisions: set[int] = set()          # chỉ số non-member synthetic bị trùng thành viên
    explicit_negatives: list[bytes] | None = None
    excluded_collisions: int | None = None
    if input_path is not None:
        input_path = Path(input_path)
        if not input_path.is_file():
            raise ValueError(f"Không tìm thấy file đầu vào: {input_path}")
        input_bytes = input_path.stat().st_size
        input_sha256 = _sha256_file(input_path)
        neg_discard: set[bytes] | None = None
        if resolved_negatives_file is not None:
            explicit_negatives = _read_negatives_file(resolved_negatives_file)
            neg_discard = set(explicit_negatives)
        else:
            excluded_collisions = 0

        # Lượt 1: đếm thành viên (bỏ dòng rỗng) và loại non-member trùng thành viên.
        member_total = 0
        for line in iter_password_file(input_path, limit=limit):
            member_total += 1
            if neg_discard is not None:
                neg_discard.discard(line)
            elif negatives > 0:
                idx = _generated_negative_index(line, seed, negatives)
                if idx is not None:
                    collisions.add(idx)
        if member_total == 0:
            raise ValueError(f"File đầu vào không có mật khẩu nào (dòng không rỗng): {input_path}")
        if neg_discard is not None:
            explicit_negatives = [neg for neg in explicit_negatives or [] if neg in neg_discard]
            neg_discard = None
        else:
            excluded_collisions = len(collisions)
        source_info = {
            "kind": "file",
            "path": str(input_path),
            "bytes": input_bytes,
            "sha256": input_sha256,
            "limit": limit,
            "lines_used": member_total,
        }
    else:
        member_total = synthetic_count  # type: ignore[assignment]
        if resolved_negatives_file is not None:
            explicit_negatives = _read_negatives_file(resolved_negatives_file)
            # Với thành viên synthetic, loại non-member trùng mẫu thành viên (nếu có).
            explicit_negatives = [
                neg for neg in explicit_negatives
                if _synthetic_member_index(neg, seed, member_total) is None
            ]
        else:
            excluded_collisions = 0
        source_info = {"kind": "synthetic", "seed": seed}

    # ---- Bước 2: tham số tối ưu + dựng bộ lọc ------------------------------
    m_bits, k_hashes = optimal_params(member_total, max_bytes, reserve_ratio=reserve_ratio)
    bloom = BloomFilter(m_bits, k_hashes)
    sample_indices = _sample_indices(member_total, member_sample, seed)
    sampled_members: list[bytes] = []

    t_build = time.perf_counter()
    add = bloom.add
    if input_path is not None:
        wanted = set(sample_indices)
        for ordinal, line in enumerate(iter_password_file(input_path, limit=limit)):
            add(line)
            if ordinal in wanted:
                sampled_members.append(line)
        del wanted
    else:
        for i in range(member_total):
            add(synthetic_member(seed, i))
    build_seconds = time.perf_counter() - t_build
    if bloom.n_items != member_total:  # pragma: no cover - bất biến
        raise RuntimeError(f"n_items={bloom.n_items} khác số thành viên dự kiến {member_total}")

    # ---- Bước 3: lưu PAFL + đọc lại từ đĩa ---------------------------------
    t_save = time.perf_counter()
    bloom.save(output_path)
    save_seconds = time.perf_counter() - t_save

    file_bytes = output_path.stat().st_size
    file_sha256 = _sha256_file(output_path)
    t_verify = time.perf_counter()
    loaded = BloomFilter.load(output_path)
    reload_matches = (
        loaded.m_bits == bloom.m_bits
        and loaded.k_hashes == bloom.k_hashes
        and loaded.n_items == bloom.n_items
        and loaded.hash_id == bloom.hash_id
        and loaded.bit_count() == bloom.bit_count()
    )

    # ---- Bước 4: 0 âm tính giả trên mẫu thành viên -------------------------
    contains = loaded.__contains__
    false_negatives = 0
    fn_indices: list[int] = []
    if input_path is not None:
        for ordinal, line in zip(sample_indices, sampled_members):
            if not contains(line):
                false_negatives += 1
                if len(fn_indices) < 20:
                    fn_indices.append(ordinal)
        if len(sampled_members) != len(sample_indices):  # pragma: no cover - bất biến
            raise RuntimeError("Số mẫu thành viên thu được khác dự kiến")
    else:
        for ordinal in sample_indices:
            if not contains(synthetic_member(seed, ordinal)):
                false_negatives += 1
                if len(fn_indices) < 20:
                    fn_indices.append(ordinal)
    member_sample_checked = len(sample_indices)

    # ---- Bước 5: đo FPR trên tập non-member --------------------------------
    false_positives = 0
    negatives_checked = 0
    if explicit_negatives is not None:
        for neg in explicit_negatives:
            negatives_checked += 1
            if contains(neg):
                false_positives += 1
    else:
        for i in range(negatives):
            if i in collisions:
                continue
            negatives_checked += 1
            if contains(synthetic_nonmember(seed, i)):
                false_positives += 1
    verify_seconds = time.perf_counter() - t_verify

    # ---- Bước 6: so sánh lý thuyết & thống kê -------------------------------
    fpr_theory = theoretical_fpr(loaded.m_bits, loaded.k_hashes, loaded.n_items)
    fill_theory = -math.expm1(-(loaded.k_hashes * loaded.n_items) / loaded.m_bits)
    bit_count = loaded.bit_count()
    fill_actual = bit_count / loaded.m_bits
    fpr_from_fill = fill_actual ** loaded.k_hashes

    if negatives_checked > 0:
        measured_fpr: float | None = false_positives / negatives_checked
        expected_fp: float | None = negatives_checked * fpr_theory
        sd = math.sqrt(negatives_checked * fpr_theory * (1.0 - fpr_theory))
        if sd > 0.0:
            z_score: float | None = (false_positives - expected_fp) / sd
        else:
            z_score = 0.0 if false_positives == expected_fp else math.inf
        fpr_ratio: float | None = measured_fpr / fpr_theory if fpr_theory > 0 else None
        fpr_ci95: list[float] | None = list(wilson_interval(false_positives, negatives_checked))
        fpr_matches = abs(z_score) <= FPR_SIGMA_TOLERANCE
    else:
        measured_fpr = expected_fp = z_score = fpr_ratio = fpr_ci95 = None
        fpr_matches = True  # không có mẫu non-member để bác bỏ

    # ---- Bước 7: tổng hợp kiểm tra + báo cáo --------------------------------
    checks: dict[str, bool] = {
        "within_budget": file_bytes <= max_bytes,
        "file_size_matches_header": file_bytes == HEADER_SIZE + (loaded.m_bits + 7) // 8,
        "reload_roundtrip": reload_matches,
        "zero_false_negatives": false_negatives == 0,
        "fpr_matches_theory": fpr_matches,
    }
    if negatives_checked == 0:
        checks["fpr_measured"] = False
    else:
        checks["fpr_measured"] = True
    if demo_check:
        checks["n_items_ge_10_7"] = loaded.n_items >= 10_000_000
        checks["negatives_ge_10_6"] = negatives_checked >= 1_000_000
        checks["budget_le_20_mb"] = file_bytes <= 20_000_000
        checks["member_sample_nonempty"] = member_sample_checked >= 1
    passed = all(checks.values())
    total_seconds = time.perf_counter() - started

    report: dict = {
        "schema": "passaudit-bloom-report-v1",
        "mode": "demo-check" if demo_check else ("file" if input_path is not None else "synthetic"),
        "source": source_info,
        "negatives": {
            "kind": "file" if resolved_negatives_file is not None else "synthetic",
            "path": str(resolved_negatives_file) if resolved_negatives_file is not None else None,
            "seed": seed,
            "requested": negatives if resolved_negatives_file is None else None,
            "checked": negatives_checked,
            "excluded_collisions_with_members": excluded_collisions,
            "verified_absent": True,
        },
        "params": {
            "format_version": FORMAT_VERSION,
            "hash_id": HASH_SHA256_DOUBLE,
            "header_bytes": HEADER_SIZE,
            "max_bytes": max_bytes,
            "reserve_ratio": float(reserve_ratio),
            "m_bits": loaded.m_bits,
            "k_hashes": loaded.k_hashes,
            "n_items": loaded.n_items,
            "payload_bytes": loaded.payload_bytes,
            "bits_per_item": loaded.m_bits / loaded.n_items,
        },
        "file": {
            "path": str(output_path),
            "bytes": file_bytes,
            "mb": file_bytes / 1_000_000,
            "mib": file_bytes / (1 << 20),
            "sha256": file_sha256,
            "within_budget": file_bytes <= max_bytes,
        },
        "theory": {
            "fpr": fpr_theory,
            "one_in": (1.0 / fpr_theory) if fpr_theory > 0 else None,
            "fill_ratio": fill_theory,
            "expected_false_positives": expected_fp,
        },
        "observed": {
            "bit_count": bit_count,
            "fill_ratio": fill_actual,
            "fpr_from_fill": fpr_from_fill,
            "member_sample_checked": member_sample_checked,
            "false_negatives": false_negatives,
            "false_negative_member_indices": fn_indices,
            "negative_sample_checked": negatives_checked,
            "false_positives": false_positives,
            "measured_fpr": measured_fpr,
            "fpr_ratio_measured_over_theory": fpr_ratio,
            "fpr_z_score": z_score,
            "fpr_ci95_wilson": fpr_ci95,
            "fpr_sigma_tolerance": FPR_SIGMA_TOLERANCE,
        },
        "checks": checks,
        "passed": passed,
        "timings_seconds": {
            "build": build_seconds,
            "save": save_seconds,
            "reload_and_verify": verify_seconds,
            "total": total_seconds,
            "process_uptime": time.perf_counter() - _T0,
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    }

    if report_path is not None:
        _write_json_atomic(report_path, report)

    if verbose:
        _print_summary(report, report_path)

    return report


def _fmt_int(value: int) -> str:
    return f"{value:,}"


def _print_summary(report: dict, report_path: Path | None) -> None:
    src = report["source"]
    if src["kind"] == "synthetic":
        src_text = f"synthetic(seed={src['seed']})"
    else:
        src_text = f"file({_ascii(src['path'])}, {_fmt_int(src['bytes'])} bytes, sha256={src['sha256'][:16]}...)"
    params = report["params"]
    file_info = report["file"]
    theory = report["theory"]
    obs = report["observed"]
    timings = report["timings_seconds"]

    print(f"[PAFL] mode={report['mode']} source={src_text}")
    print(
        f"[PAFL] n={_fmt_int(params['n_items'])} m_bits={_fmt_int(params['m_bits'])} "
        f"k={params['k_hashes']} hash_id={params['hash_id']} format_v={params['format_version']}"
    )
    budget_mark = "OK" if file_info["within_budget"] else "FAIL"
    print(
        f"[PAFL] file={_ascii(file_info['path'])} bytes={_fmt_int(file_info['bytes'])} "
        f"({file_info['mb']:.3f} MB / {file_info['mib']:.3f} MiB) "
        f"budget={_fmt_int(params['max_bytes'])} [{budget_mark}] sha256={file_info['sha256'][:16]}..."
    )
    if theory["one_in"]:
        print(f"[PAFL] theory: fpr={theory['fpr']:.8f} (~1/{theory['one_in']:.1f}) fill={theory['fill_ratio']:.6f}")
    else:
        print(f"[PAFL] theory: fpr={theory['fpr']:.8f} fill={theory['fill_ratio']:.6f}")
    print(
        f"[PAFL] observed: bits={_fmt_int(obs['bit_count'])} fill={obs['fill_ratio']:.6f} "
        f"fpr_from_fill={obs['fpr_from_fill']:.8f}"
    )
    print(
        f"[PAFL] false negatives: {obs['false_negatives']}/{_fmt_int(obs['member_sample_checked'])}"
        f" | false positives: {_fmt_int(obs['false_positives'])}/{_fmt_int(obs['negative_sample_checked'])}"
    )
    if obs["measured_fpr"] is not None:
        ci = obs["fpr_ci95_wilson"]
        ratio = obs["fpr_ratio_measured_over_theory"]
        ratio_text = f"{ratio:.4f}" if ratio is not None else "n/a (FPR lý thuyết underflow 0)"
        print(
            f"[PAFL] measured_fpr={obs['measured_fpr']:.8f} ratio={ratio_text} "
            f"z={obs['fpr_z_score']:+.2f} (|z|<={obs['fpr_sigma_tolerance']:.1f}) "
            f"ci95=[{ci[0]:.8f}, {ci[1]:.8f}]"
        )
    print(
        f"[PAFL] timings(s): build={timings['build']:.2f} save={timings['save']:.2f} "
        f"verify={timings['reload_and_verify']:.2f} total={timings['total']:.2f}"
    )
    failed = [name for name, ok in report["checks"].items() if not ok]
    print(f"[PAFL] checks: {len(report['checks']) - len(failed)}/{len(report['checks'])} passed"
          + (f" | FAILED: {', '.join(failed)}" if failed else ""))
    if report_path is not None:
        print(f"[PAFL] report={_ascii(report_path)}")
    print(f"[PAFL] RESULT: {'PASS' if report['passed'] else 'FAIL'}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Xây bộ lọc Bloom PAFL (M4) và đo FPR trên tập non-member tách rời.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo-check", action="store_true",
                        help="kiểm chứng N3 đầy đủ: 10^7 thành viên synthetic, 2×10^6 non-member, xuất báo cáo")
    source.add_argument("--synthetic", type=int, metavar="N",
                        help="dựng bộ lọc từ N thành viên synthetic tất định (seed cố định)")
    source.add_argument("--input", type=Path, metavar="PATH",
                        help="file danh sách mật khẩu (mỗi dòng một mật khẩu, byte thô)")
    parser.add_argument("--output", type=Path, default=None,
                        help=f"đường dẫn bloom.bin (mặc định: {DEFAULT_OUTPUT})")
    parser.add_argument("--report", type=Path, default=None,
                        help="ghi báo cáo JSON (mặc định với --demo-check: data/raw/bloom_demo_report.json)")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES,
                        help=f"ngân sách kích thước file tối đa (mặc định: {DEFAULT_MAX_BYTES})")
    parser.add_argument("--reserve-ratio", type=float, default=DEFAULT_RESERVE_RATIO,
                        help=f"tỉ lệ ngân sách dự phòng (mặc định: {DEFAULT_RESERVE_RATIO})")
    parser.add_argument("--negatives", type=int, default=None,
                        help="số non-member synthetic để đo FPR (mặc định: 10^6; --demo-check: 2×10^6)")
    parser.add_argument("--negatives-file", type=Path, default=None,
                        help="file non-member riêng (mỗi dòng một mật khẩu); sẽ kiểm tra vắng mặt khỏi tập thành viên")
    parser.add_argument("--member-sample", type=int, default=None,
                        help="số thành viên lấy mẫu kiểm tra 0 âm tính giả (mặc định: 10^5; --demo-check: 2×10^5)")
    parser.add_argument("--seed", type=int, default=SYNTHETIC_SEED,
                        help=f"seed cố định cho dữ liệu synthetic (mặc định: {SYNTHETIC_SEED})")
    parser.add_argument("--limit", type=int, default=None,
                        help="chỉ dùng tối đa N dòng không rỗng đầu tiên của --input")
    parser.add_argument("--strict", action="store_true",
                        help="trả mã thoát 1 nếu có kiểm tra thất bại (luôn bật với --demo-check)")
    parser.add_argument("--quiet", action="store_true", help="không in tóm tắt ra stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    # argparse help có chú thích tiếng Việt; dùng backslashreplace để lệnh
    # --help không văng UnicodeEncodeError trên Windows console cp1252.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.demo_check:
        if args.negatives_file is not None:
            parser.error("--negatives-file không dùng với --demo-check")
        output = args.output or DEFAULT_OUTPUT
        report_path = args.report or DEFAULT_DEMO_REPORT
        strict = True
        synthetic_count = None
        input_path = None
        demo_check = True
    else:
        output = args.output or DEFAULT_OUTPUT
        report_path = args.report
        strict = args.strict
        synthetic_count = args.synthetic
        input_path = args.input
        demo_check = False

    try:
        report = run_build(
            input_path=input_path,
            synthetic_count=synthetic_count,
            output_path=output,
            report_path=report_path,
            max_bytes=args.max_bytes,
            reserve_ratio=args.reserve_ratio,
            negatives=args.negatives,
            negatives_file=args.negatives_file,
            member_sample=args.member_sample,
            seed=args.seed,
            limit=args.limit,
            demo_check=demo_check,
            verbose=not args.quiet,
        )
    except (ValueError, OSError) as exc:
        print(f"[PAFL] ERROR: {_ascii(exc)}", file=sys.stderr)
        return 2
    return 0 if (report["passed"] or not strict) else 1


if __name__ == "__main__":
    raise SystemExit(main())
