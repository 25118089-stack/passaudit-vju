"""FastAPI application for policy counting and local generation services."""
from __future__ import annotations

import json
import math
import os
import random
import time
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any, Callable, Union

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from api.schemas import (
    CompareRequest,
    CountRequest,
    MarkovEstimateRequest,
    PassphraseRequest,
    PatternsRequest,
    PinsRequest,
    PolicyInput,
    SampleRequest,
)
from core.counting import count_len_steps, entropy_big, format_duration
from core.dfa import DEFAULT_CLASSES
from core.markov import MarkovModel
from core.monte_carlo import MonteCarloGuessEstimator
from core.patterns import count_pins, unlock_pattern_counts
from core.sampling import generate_passphrase

MAX_BODY_BYTES = 64 * 1024
PRESETS: dict[str, Decimal] = {
    "online": Decimal("100"),
    "gpu": Decimal("10000000000"),
}
_CLASS_INDEX = {"lower": 0, "upper": 1, "digit": 2, "symbol": 3}


def _classes_for(policy: PolicyInput) -> list[str]:
    if policy.alphabet_mode == "custom":
        return [policy.custom_alphabet or ""]
    if policy.alphabet_mode == "ascii94":
        return [*DEFAULT_CLASSES[:3], "".join(ch for ch in DEFAULT_CLASSES[3] if ch != " ")]
    return list(DEFAULT_CLASSES)


def _build_dfa(policy: PolicyInput):
    from core.dfa import PolicyDFA

    classes = _classes_for(policy)
    if policy.alphabet_mode == "custom":
        required = [0 for name in policy.required if name == "custom"]
    else:
        required = [_CLASS_INDEX[name] for name in policy.required]
    return PolicyDFA(required, policy.r, bans=policy.bans, classes=classes)


def _decimal_seconds(count: int, speed: Union[Decimal, int, float]) -> Decimal:
    """Expected average guesses converted to seconds without float overflow."""
    with localcontext() as context:
        context.prec = 50
        if isinstance(speed, Decimal):
            rate = speed
        else:
            rate = Decimal(str(speed))
        return Decimal(count) / (Decimal(2) * rate)


def _duration(seconds: Decimal) -> str:
    if seconds <= 0:
        return "0 giây"
    if seconds < 1:
        return format_duration(float(seconds))
    return format_duration(int(seconds))


def _time_result(count: int, speed: Union[Decimal, int, float]) -> dict[str, str]:
    seconds = _decimal_seconds(count, speed)
    return {"seconds": str(seconds), "formatted": _duration(seconds)}


def _policy_result(policy: PolicyInput) -> dict[str, Any]:
    started = time.perf_counter()
    dfa = _build_dfa(policy)
    ways = dfa.ways_table(policy.max)
    counts_by_length = {
        length: ways[length][dfa.start]
        for length in range(policy.min, policy.max + 1)
    }
    count = sum(counts_by_length.values())
    elapsed_ms = (time.perf_counter() - started) * 1000
    sigma = sum(len(chars) for chars in dfa.classes)
    unrestricted = sum(sigma**length for length in range(policy.min, policy.max + 1))
    reduction_count = unrestricted - count
    if unrestricted:
        with localcontext() as context:
            context.prec = 30
            ratio = Decimal(reduction_count) / Decimal(unrestricted)
        reduction_ratio = float(ratio)
    else:
        reduction_ratio = 0.0

    steps: list[dict[str, Any]] | None = None
    if policy.r == 0 and not policy.bans:
        required_sizes = [len(dfa.classes[index]) for index in dfa.req]
        steps = []
        for length in range(policy.min, policy.max + 1):
            detail = count_len_steps(sigma, required_sizes, length).as_dict()
            detail["total"] = str(detail["total"])
            for group in detail["steps"]:
                group["subtotal"] = str(group["subtotal"])
                for term in group["terms"]:
                    term["value"] = str(term["value"])
            steps.append({"length": length, **detail})

    speed = Decimal(str(policy.speed))
    presets = {
        name: {
            "speed_per_second": str(rate),
            **_time_result(count, rate),
        }
        for name, rate in PRESETS.items()
    }
    return {
        "count": str(count),
        "entropy": entropy_big(count),
        "steps": steps,
        "reduction": {
            "unrestricted": str(unrestricted),
            "restricted": str(count),
            "reduced": str(reduction_count),
            "ratio": reduction_ratio,
            "entropy_loss_bits": (
                entropy_big(unrestricted) - entropy_big(count)
                if count > 0 and unrestricted > 0
                else None
            ),
        },
        "expected_crack_time": {
            "speed_per_second": str(speed),
            **_time_result(count, speed),
        },
        "presets": presets,
        "dfa_stats": {
            "states_raw": dfa.raw_num_states,
            "states_min": dfa.num_states,
            "elapsed_ms": round(elapsed_ms, 3),
        },
        "by_length": [
            {
                "length": length,
                "count": str(length_count),
                "entropy": entropy_big(length_count),
            }
            for length, length_count in counts_by_length.items()
        ],
    }


class BodySizeLimitMiddleware:
    """Bound buffered JSON bodies, including chunked requests without a length."""

    def __init__(self, app: Callable[..., Any], max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        raw_length = headers.get(b"content-length")
        if raw_length is not None:
            try:
                if int(raw_length) > self.max_bytes:
                    await self._too_large(scope, receive, send)
                    return
            except ValueError:
                await JSONResponse(
                    status_code=400,
                    content={"detail": "Content-Length không hợp lệ"},
                )(scope, receive, send)
                return

        chunks: list[bytes] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > self.max_bytes:
                await self._too_large(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        body = b"".join(chunks)
        delivered = False

        async def replay() -> dict[str, Any]:
            nonlocal delivered
            if delivered:
                return {"type": "http.disconnect"}
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)

    @staticmethod
    async def _too_large(
        scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]
    ) -> None:
        response = JSONResponse(
            status_code=422,
            content={"detail": f"Nội dung yêu cầu vượt quá giới hạn {MAX_BODY_BYTES} byte"},
        )
        await response(scope, receive, send)


app = FastAPI(
    title="PassAudit API",
    description="API đếm không gian chính sách, sinh mẫu và thống kê cục bộ. Không nhận mật khẩu người dùng để đánh giá.",
    version="1.0.0",
)
app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_BODY_BYTES)
allowed_origins = os.environ.get("PASSAUDIT_ALLOWED_ORIGINS", "")
explicit_origins = [origin.strip() for origin in allowed_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=explicit_origins,
    allow_origin_regex=r"^https?://((localhost|127\.0\.0\.1)(:\d+)?|([a-zA-Z0-9-]+\.)*vercel\.app)$",
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Accept"],
)

model_path = os.environ.get("PASSAUDIT_MARKOV_MODEL")
try:
    app.state.markov_model = (
        MarkovModel.load(model_path)
        if model_path and Path(model_path).is_file()
        else None
    )
except (OSError, ValueError, KeyError, TypeError):
    # A missing or malformed optional model must not prevent the API from booting.
    app.state.markov_model = None


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    malformed_json = any(error.get("type") in {"json_invalid", "value_error.jsondecode"} for error in errors)
    if malformed_json:
        return JSONResponse(status_code=400, content={"detail": "JSON không hợp lệ; vui lòng kiểm tra cú pháp nội dung gửi lên"})
    first = errors[0] if errors else {}
    loc = first.get("loc", ())
    field = str(loc[-1]) if loc else "dữ liệu"
    messages = {
        "missing": f"Thiếu trường bắt buộc: {field}",
        "extra_forbidden": f"Trường không được hỗ trợ: {field}",
        "greater_than": f"{field} phải lớn hơn 0",
        "greater_than_equal": f"Giá trị {field} nhỏ hơn giới hạn cho phép",
        "less_than_equal": f"Giá trị {field} vượt giới hạn cho phép",
        "string_type": f"{field} phải là chuỗi",
        "int_type": f"{field} phải là số nguyên",
        "bool_type": f"{field} phải là true hoặc false",
        "float_type": f"{field} phải là số",
        "finite_number": f"{field} phải là số hữu hạn",
    }
    detail = messages.get(first.get("type", ""), first.get("msg", "Dữ liệu đầu vào không hợp lệ"))
    if detail.startswith("Value error, "):
        detail = detail.removeprefix("Value error, ")
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(Exception)
async def unexpected_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": "Đã xảy ra lỗi nội bộ; vui lòng thử lại"})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "PassAudit API"}


@app.get("/", response_model=None)
def home() -> FileResponse | RedirectResponse:
    root = Path(__file__).resolve().parents[1]
    index_path = root / "frontend" / "dist" / "index.html"
    if not index_path.is_file():
        index_path = root / "web" / "index.html"
    if index_path.is_file():
        return FileResponse(index_path, media_type="text/html")
    return RedirectResponse(url="/docs")


@app.get("/results/{report_path:path}", response_model=None)
def experiment_report(report_path: str) -> FileResponse:
    """Serve generated, non-sensitive experiment files from the local results folder."""
    root = Path(__file__).resolve().parents[1] / "results"
    candidate = (root / report_path).resolve()
    if root.resolve() not in candidate.parents or candidate.suffix.lower() not in {".json", ".png", ".csv"} or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Chưa có báo cáo thực nghiệm")
    return FileResponse(candidate)


@app.post("/api/count")
def count_endpoint(payload: CountRequest) -> dict[str, Any]:
    try:
        return _policy_result(payload)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Chính sách không hợp lệ: {exc}") from exc


@app.post("/api/compare")
def compare_endpoint(payload: CompareRequest) -> dict[str, Any]:
    result_a = _policy_result(payload.a)
    result_b = _policy_result(payload.b)
    count_a = int(result_a["count"])
    count_b = int(result_b["count"])
    entropy_a = result_a["entropy"]
    entropy_b = result_b["entropy"]
    if count_b:
        with localcontext() as context:
            context.prec = 40
            count_ratio = str(Decimal(count_a) / Decimal(count_b))
    else:
        count_ratio = "infinity" if count_a else "undefined"
    time_a = _decimal_seconds(count_a, Decimal(str(payload.a.speed)))
    time_b = _decimal_seconds(count_b, Decimal(str(payload.b.speed)))
    curve_a = {item["length"]: item["count"] for item in result_a["by_length"]}
    curve_b = {item["length"]: item["count"] for item in result_b["by_length"]}
    lo = min(payload.a.min, payload.b.min)
    hi = max(payload.a.max, payload.b.max)
    return {
        "a": result_a,
        "b": result_b,
        "count_ratio_a_to_b": count_ratio,
        "entropy_difference_bits_a_minus_b": (
            entropy_a - entropy_b
            if entropy_a is not None and entropy_b is not None
            else None
        ),
        "expected_crack_time_difference_seconds_a_minus_b": str(time_a - time_b),
        "curve": [
            {"length": length, "a": curve_a.get(length, "0"), "b": curve_b.get(length, "0")}
            for length in range(lo, hi + 1)
        ],
    }


@app.post("/api/sample")
def sample_endpoint(payload: SampleRequest) -> dict[str, Any]:
    dfa = _build_dfa(payload)
    try:
        from core.sampling import sample_uniform

        password = sample_uniform(dfa, payload.min, payload.max)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Không thể sinh mẫu: {exc}") from exc
    return {"password": password, "length": len(password), "uniform": True}


@app.post("/api/passphrase")
def passphrase_endpoint(payload: PassphraseRequest) -> dict[str, Any]:
    try:
        return dict(generate_passphrase(payload.num_words, payload.separator, payload.add_digit))
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail=f"Chưa thể tạo cụm từ: {exc}") from exc


def _json_safe_estimate(estimate: Any) -> dict[str, Any]:
    values = estimate.to_dict()
    float_fields = (
        "guess_number",
        "log10_guesses",
        "variance",
        "std_err",
        "ci_95_low",
        "ci_95_high",
        "variance_of_mean",
    )
    for field in float_fields:
        value = values.get(field)
        if isinstance(value, float) and not math.isfinite(value):
            values[field] = None
    return values


@app.post("/api/markov/estimate")
def markov_estimate_endpoint(payload: MarkovEstimateRequest) -> dict[str, Any]:
    model: MarkovModel | None = app.state.markov_model
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Mô hình Markov chưa được nạp. Hãy cấu hình PASSAUDIT_MARKOV_MODEL tới tệp model đã huấn luyện.",
        )
    rng = random.Random(payload.seed)
    targets = [model.sample_password(rng, max_length=payload.max_length) for _ in range(payload.n_targets)]
    estimates = MonteCarloGuessEstimator(model).estimate_many(
        targets, n_samples=payload.n_samples, rng=rng
    )
    distinct = list(dict.fromkeys(targets))
    return {
        "method": "Monte Carlo Dell'Amico–Filippone",
        "n_samples": payload.n_samples,
        "n_targets": len(distinct),
        "estimates": [
            {"target_index": index, **_json_safe_estimate(estimates[target])}
            for index, target in enumerate(distinct)
        ],
        "privacy": "Các mục tiêu được sinh nội bộ; API không nhận mật khẩu từ người gọi.",
    }


@app.post("/api/patterns")
def patterns_endpoint(_payload: PatternsRequest) -> dict[str, Any]:
    return unlock_pattern_counts()


@app.post("/api/pins")
def pins_endpoint(payload: PinsRequest) -> dict[str, Any]:
    result = count_pins(
        payload.min_len,
        payload.max_len,
        no_repeat=payload.no_repeat,
        no_adj_repeat=payload.no_adj_repeat,
        no_sequential=payload.no_sequential,
        ban_years=payload.ban_years,
    )
    result["total"] = str(result["total"])
    result["unrestricted_total"] = str(result["unrestricted_total"])
    result["by_length"] = {
        length: str(count) for length, count in result["by_length"].items()
    }
    return result


# Vite's hashed JS/CSS assets are served when the frontend has been built.
_frontend_assets = Path(__file__).resolve().parents[1] / "frontend" / "dist" / "assets"
if _frontend_assets.is_dir():
    app.mount("/assets", StaticFiles(directory=_frontend_assets), name="frontend-assets")
