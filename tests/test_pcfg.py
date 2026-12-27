import itertools
import math
import random
import string

import pytest

from core.pcfg import PCFGModel, parse_password, parse_structure, structure_string


def test_parse_structure_is_lossless_and_matches_weir_style_example():
    password = "Pass123!"
    segments = parse_password(password)
    assert [(segment.kind, segment.text, segment.length) for segment in segments] == [
        ("U", "P", 1), ("L", "ass", 3), ("D", "123", 3), ("S", "!", 1),
    ]
    assert "".join(segment.text for segment in segments) == password
    assert parse_structure(password) == (("U", 1), ("L", 3), ("D", 3), ("S", 1))
    assert structure_string(password) == "U1 L3 D3 S1"
    assert parse_password("") == ()
    assert "".join(part.text for part in parse_password("abc\nÉ5")) == "abc\nÉ5"


def test_smoothed_model_scores_unseen_segments_and_base_structures():
    model = PCFGModel.fit(["word123", "hello456", "ADMIN!", "pAss9?"])
    # This run-type sequence was not observed, and its segment strings/lengths
    # are unseen too; every smoothed factor must still assign positive mass.
    unseen = "!??ABC0000xyz"
    assert math.isfinite(model.log_prob(unseen))
    assert model.probability(unseen) > 0
    assert math.isfinite(model.log10_probability(unseen))


def test_type_length_and_segment_conditionals_are_normalized():
    model = PCFGModel.fit(["aA1!", "aB2?", "xyz09#", "7", ""] , alpha=0.35)
    for previous in (None, "L", "U", "D", "S"):
        outgoing = sum(model.type_transition_probability(previous, nxt) for nxt in ("L", "U", "D", "S", None))
        assert outgoing == pytest.approx(1.0, abs=1e-12)
    for kind in ("L", "U", "D", "S"):
        assert math.fsum(model.length_probability(kind, length) for length in range(1, 150)) == pytest.approx(1.0, abs=1e-12)

    alphabets = {"L": string.ascii_lowercase, "U": string.ascii_uppercase, "D": string.digits, "S": string.punctuation + " "}
    for kind, alphabet in alphabets.items():
        mass = math.fsum(model.segment_probability(kind, char) for char in alphabet)
        assert mass == pytest.approx(1.0, abs=1e-12)


def test_same_class_transitions_have_zero_mass_and_legal_choices_normalize():
    model = PCFGModel.fit(["aA1!", "bB2?", "xyz09#", "7"])
    for kind in ("L", "U", "D", "S"):
        assert model.type_transition_probability(kind, kind) == 0.0
        legal_mass = sum(
            model.type_transition_probability(kind, next_type)
            for next_type in ("L", "U", "D", "S", None)
            if next_type != kind
        )
        assert legal_mass == pytest.approx(1.0, abs=1e-12)


def test_empirical_cdf_sampling_can_select_the_third_length_and_segment():
    alpha = 1e-12
    length_model = PCFGModel.fit(["a" * length for length in (3, 4, 5) for _ in range(10)], alpha=alpha)
    segment_model = PCFGModel.fit([segment for segment in ("a", "b", "c") for _ in range(10)], alpha=alpha)

    length_rng = random.Random(3005)
    segment_rng = random.Random(3006)
    length_counts = {length: 0 for length in (3, 4, 5)}
    segment_counts = {segment: 0 for segment in ("a", "b", "c")}
    sample_size = 6000
    for _ in range(sample_size):
        length_counts[length_model._sample_length("L", length_rng)] += 1
        segment_counts[segment_model._sample_segment("L", 1, segment_rng)] += 1

    for count in (*length_counts.values(), *segment_counts.values()):
        assert count / sample_size == pytest.approx(1 / 3, abs=0.03)
    assert length_counts[5] > 0
    assert segment_counts["c"] > 0


def test_generated_base_structure_never_has_adjacent_equal_classes(monkeypatch):
    model = PCFGModel.fit(["aA1!", "bB2?", "word123!", "Admin9$", "XYabc012?"])
    original_sample_next_type = model._sample_next_type
    observed_transitions = []

    def record_transition(previous, rng):
        next_type = original_sample_next_type(previous, rng)
        if previous is not None and next_type is not None:
            observed_transitions.append((previous, next_type))
        return next_type

    monkeypatch.setattr(model, "_sample_next_type", record_transition)
    rng = random.Random(3801)
    for _ in range(250):
        password = model.sample_password(rng)
        assert math.isfinite(model.log_prob(password))

    assert observed_transitions
    assert all(previous != next_type for previous, next_type in observed_transitions)


def test_password_probability_mass_for_a_fixed_base_structure():
    model = PCFGModel.fit(["Aaa", "Bbb", "Zzz", "Ccc", "Aab"], alpha=0.2)
    structure_mass = 0.0
    for upper in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        for lower_pair in itertools.product("abcdefghijklmnopqrstuvwxyz", repeat=2):
            password = upper + "".join(lower_pair)
            structure_mass += model.probability(password)
    assert structure_mass == pytest.approx(math.exp(model.log_structure_probability("Aaa")), abs=1e-12)


def test_seeded_generation_and_monte_carlo_estimates_are_reproducible():
    model = PCFGModel.fit(["pass123!", "hello456?", "Admin007#", "word999$"])
    first_rng, second_rng = random.Random(202610), random.Random(202610)
    first = [model.sample_password(first_rng) for _ in range(24)]
    second = [model.sample_password(second_rng) for _ in range(24)]
    assert first == second
    assert all(math.isfinite(model.log_prob(password)) for password in first)

    estimate_a = model.estimate_guess_number("guest321!", n_samples=250, rng=random.Random(741))
    estimate_b = model.estimate_guess_number("guest321!", n_samples=250, rng=random.Random(741))
    assert estimate_a == estimate_b
    assert estimate_a.n_samples == 250
    assert estimate_a.guess_number >= 1
    assert estimate_a.log10_guesses >= 0


def test_guess_curve_svg_can_be_written_without_optional_plot_packages(tmp_path):
    from experiments.compare_markov_pcfg import _write_svg_curve

    curve = [{
        "log10_guess_limit": 0,
        "markov_cracked_percent": 0.0,
        "pcfg_cracked_percent": 0.0,
        "zxcvbn_cracked_percent": None,
    }, {
        "log10_guess_limit": 1,
        "markov_cracked_percent": 50.0,
        "pcfg_cracked_percent": 100.0,
        "zxcvbn_cracked_percent": 25.0,
    }]
    output = tmp_path / "curve.svg"
    _write_svg_curve(output, curve)
    svg = output.read_text(encoding="utf-8")
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert "Markov + Monte Carlo" in svg and "PCFG + Monte Carlo" in svg


def test_experiment_uses_the_same_seeded_split_as_m5(tmp_path):
    from experiments.compare_markov_pcfg import load_split as pcfg_load_split
    from experiments.eval_strength import load_split as m5_load_split

    corpus = tmp_path / "split-corpus.txt"
    corpus.write_text("\n".join(f"sample-{index:04d}A!" for index in range(5000)) + "\n", encoding="utf-8")
    assert pcfg_load_split(corpus, seed=2026, test_size=25, test_bucket=0) == m5_load_split(corpus, seed=2026, test_size=25, test_bucket=0)


def test_validation_rejects_invalid_smoothing_and_segment_inputs():
    with pytest.raises(ValueError):
        PCFGModel(alpha=0)
    with pytest.raises(ValueError):
        PCFGModel(length_prior_p=1)
    model = PCFGModel.fit(["abc"])
    with pytest.raises(ValueError):
        model.log_segment_probability("L", "A")
    with pytest.raises(TypeError):
        parse_password(123)  # type: ignore[arg-type]
