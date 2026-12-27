"""Integration tests for the FastAPI service, including R6 input handling."""
from __future__ import annotations

import json
import math
import time

from fastapi.testclient import TestClient

from api.main import app
from core.markov import MarkovModel
from core.monte_carlo import GuessEstimate

client = TestClient(app)


def policy(**overrides):
    body = {
        "min": 8,
        "max": 8,
        "required": ["lower", "upper", "digit", "symbol"],
        "r": 0,
        "bans": [],
        "alphabet_mode": "ascii95",
        "speed": 1_000_000_000,
    }
    body.update(overrides)
    return body


def test_health_and_openapi_docs_are_available():
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/api/count" in schema["paths"]
    assert "/api/markov/estimate" in schema["paths"]
    assert "/api/evaluate" not in schema["paths"]


def test_root_serves_legacy_web_page():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_count_response_includes_math_steps_reduction_and_safe_times():
    response = client.post("/api/count", json=policy())
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["count"] == "3025989069143040"
    assert result["entropy"] > 0
    assert len(result["steps"]) == 1
    assert result["reduction"]["restricted"] == result["count"]
    assert set(result["presets"]) == {"online", "gpu"}
    assert result["dfa_stats"]["states_raw"] >= result["dfa_stats"]["states_min"]
    assert result["expected_crack_time"]["seconds"]

    huge = client.post("/api/count", json=policy(min=128, max=128, required=[], speed=1))
    assert huge.status_code == 200
    assert "e" in huge.json()["expected_crack_time"]["seconds"].lower()

    subsecond = client.post("/api/count", json=policy(min=0, max=0, required=[], speed=1))
    assert subsecond.status_code == 200
    assert subsecond.json()["expected_crack_time"]["formatted"] == "0.5 giây"


def test_count_with_automaton_constraints_omits_inclusion_exclusion_steps():
    response = client.post("/api/count", json=policy(min=4, max=8, r=2, bans=["admin"]))
    assert response.status_code == 200
    assert response.json()["steps"] is None


def test_count_long_range_uses_one_dp_and_matches_length_breakdown():
    started = time.perf_counter()
    response = client.post(
        "/api/count",
        json=policy(min=0, max=128, required=[], r=2, bans=["admin"]),
    )
    elapsed = time.perf_counter() - started
    assert response.status_code == 200, response.text
    result = response.json()
    assert int(result["count"]) == sum(int(item["count"]) for item in result["by_length"])
    assert elapsed < 2.0, f"/api/count với max=128 mất {elapsed:.3f}s"


def test_custom_alphabet_is_supported():
    response = client.post(
        "/api/count",
        json=policy(min=2, max=4, required=["custom"], alphabet_mode="custom", custom_alphabet="ab12"),
    )
    assert response.status_code == 200
    assert int(response.json()["count"]) > 0


def test_compare_returns_ratio_entropy_delta_and_length_curve():
    response = client.post(
        "/api/compare",
        json={"a": policy(min=4, max=6, required=[]), "b": policy(min=5, max=7, required=["lower"])},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count_ratio_a_to_b"]
    assert isinstance(data["entropy_difference_bits_a_minus_b"], (int, float))
    assert [point["length"] for point in data["curve"]] == [4, 5, 6, 7]


def test_sample_returns_a_valid_password_without_accepting_user_password_input():
    response = client.post("/api/sample", json=policy(min=8, max=12, r=2, bans=["abc"]))
    assert response.status_code == 200, response.text
    password = response.json()["password"]
    assert 8 <= len(password) <= 12
    assert "abc" not in password
    assert not any(password[i] == password[i + 1] == password[i + 2] for i in range(len(password) - 2))
    assert client.post("/api/markov/estimate", json={"password": "never-send-this"}).status_code == 422


def test_passphrase_endpoint():
    response = client.post("/api/passphrase", json={"num_words": 4, "separator": ".", "add_digit": True})
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result["words"]) == 4
    assert result["passphrase"].endswith(result["digit"])
    assert result["entropy_bits"] > result["base_entropy_bits"]


def test_markov_returns_friendly_503_without_model_and_estimate_when_loaded():
    app.state.markov_model = None
    response = client.post("/api/markov/estimate", json={"n_targets": 2, "n_samples": 8, "seed": 7})
    assert response.status_code == 503
    assert "Mô hình Markov" in response.json()["detail"]

    app.state.markov_model = MarkovModel.fit(["ab", "ba", "aa", "bb"], order=1, alphabet="ab")
    try:
        result = client.post(
            "/api/markov/estimate",
            json={"n_targets": 2, "n_samples": 8, "max_length": 4, "seed": 7},
        )
        assert result.status_code == 200, result.text
        data = result.json()
        assert data["n_samples"] == 8
        assert all("target_index" in item and "guess_number" in item for item in data["estimates"])
        assert all("password" not in item for item in data["estimates"])
    finally:
        app.state.markov_model = None


def test_markov_non_finite_estimates_are_returned_as_null(monkeypatch):
    app.state.markov_model = MarkovModel.fit(["ab", "ba"], order=1, alphabet="ab")

    def estimate_with_infinities(self, passwords, n_samples=10000, rng=None):
        del self, rng
        estimate = GuessEstimate(
            guess_number=math.inf,
            log10_guesses=math.inf,
            variance=math.inf,
            std_err=math.inf,
            ci_95_low=-math.inf,
            ci_95_high=math.inf,
            n_samples=n_samples,
            variance_of_mean=math.inf,
        )
        return {password: estimate for password in passwords}

    monkeypatch.setattr(
        "api.main.MonteCarloGuessEstimator.estimate_many", estimate_with_infinities
    )
    try:
        response = client.post(
            "/api/markov/estimate",
            json={"n_targets": 1, "n_samples": 4, "max_length": 4, "seed": 1},
        )
        assert response.status_code == 200, response.text
        estimate_result = response.json()["estimates"][0]
        for field in (
            "guess_number",
            "log10_guesses",
            "variance",
            "std_err",
            "ci_95_low",
            "ci_95_high",
            "variance_of_mean",
        ):
            assert estimate_result[field] is None
    finally:
        app.state.markov_model = None


def test_patterns_and_pins_endpoints():
    patterns = client.post("/api/patterns", json={})
    assert patterns.status_code == 200
    assert patterns.json()["total_4_to_9"] == 389112

    pins = client.post("/api/pins", json={"min_len": 4, "max_len": 4, "no_repeat": True})
    assert pins.status_code == 200
    assert pins.json()["total"] == "5040"

    long_pins = client.post("/api/pins", json={"min_len": 1, "max_len": 128})
    assert long_pins.status_code == 200, long_pins.text
    result = long_pins.json()
    expected_total = sum(10**length for length in range(1, 129))
    assert result["total"] == str(expected_total)
    assert result["unrestricted_total"] == str(expected_total)
    assert all(isinstance(value, str) for value in result["by_length"].values())


def test_invalid_policy_inputs_return_localized_errors_without_tracebacks():
    bad_bodies = [
        (policy(min="", max=4), 422),
        (policy(min=-1, max=4), 422),
        (policy(min=9, max=8), 422),
        (policy(min=1, max=129), 422),
        (policy(speed=0), 422),
        (policy(speed="1e11"), 422),
        (policy(required="lower"), 422),
        (policy(bans=[""]), 422),
        (policy(alphabet_mode="custom", custom_alphabet=""), 422),
    ]
    for body, expected_status in bad_bodies:
        response = client.post("/api/count", json=body)
        assert response.status_code == expected_status, response.text
        assert "detail" in response.json()
        assert "Traceback" not in response.text

    for invalid_speed in ("Infinity", "NaN"):
        body = json.dumps(policy(speed=invalid_speed)).replace(
            f'"speed": "{invalid_speed}"', f'"speed": {invalid_speed}'
        )
        response = client.post(
            "/api/count", content=body, headers={"content-type": "application/json"}
        )
        assert response.status_code == 422, response.text


def test_malformed_json_and_oversized_body_are_rejected():
    malformed = client.post("/api/count", content=b'{"min":', headers={"content-type": "application/json"})
    assert malformed.status_code == 400
    assert "JSON" in malformed.json()["detail"]

    oversized = client.post("/api/patterns", content=b" " * (64 * 1024 + 1), headers={"content-type": "application/json"})
    assert oversized.status_code == 422
    assert "giới hạn" in oversized.json()["detail"]


def test_cors_is_restricted_to_localhost_development_origins():
    allowed = client.options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    denied = client.options(
        "/api/health",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in denied.headers
