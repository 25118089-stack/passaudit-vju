"""Legacy launcher and ``handle`` adapter for the FastAPI service.

``run.bat`` and ``run.sh`` still execute this module; the actual HTTP service is
served by Uvicorn and defined in :mod:`api.main`.
"""
from __future__ import annotations

import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.main import _policy_result  # noqa: E402
from api.schemas import CountRequest  # noqa: E402
from core.advanced import patterns  # noqa: E402


def handle(path: str, data: dict[str, Any]) -> dict[str, Any] | list[int]:
    """Compatibility adapter used by the original ``test_web.py``."""
    if path == "/api/patterns":
        return patterns()
    if path not in {"/api/count", "/api/sample"}:
        raise ValueError("Endpoint không được hỗ trợ")

    payload = dict(data)
    if "bans" not in payload and payload.get("ban"):
        payload["bans"] = [payload.pop("ban")]
    else:
        payload.pop("ban", None)
    payload.setdefault("alphabet_mode", "ascii95")
    if isinstance(payload.get("speed"), str):
        parsed_speed = float(payload["speed"])
        payload["speed"] = int(parsed_speed) if parsed_speed.is_integer() else parsed_speed
    request = CountRequest(**payload)
    if path == "/api/sample":
        from api.main import _build_dfa
        from core.sampling import sample_uniform

        return {"password": sample_uniform(_build_dfa(request), request.min, request.max)}
    return _policy_result(request)


def main() -> None:
    import uvicorn

    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Mở http://127.0.0.1:{port}")
    uvicorn.run("api.main:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
