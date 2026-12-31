"""Synthetic encounter corpus tests: size, determinism, and data-quality flags."""

from __future__ import annotations

from clinical_lab.encounters import build_encounters, corpus_statistics


def test_corpus_meets_w06_size():
    _, encounters = build_encounters(seed=1, count=120)
    assert len(encounters) >= 100


def test_corpus_is_deterministic():
    _, first = build_encounters(seed=42, count=60)
    _, second = build_encounters(seed=42, count=60)
    assert [e.encounter_id for e in first] == [e.encounter_id for e in second]
    assert [e.quality_flags for e in first] == [e.quality_flags for e in second]


def test_different_seeds_diverge():
    _, first = build_encounters(seed=1, count=40)
    _, second = build_encounters(seed=2, count=40)
    assert [e.quality_flags for e in first] != [e.quality_flags for e in second]


def test_data_quality_stresses_are_present():
    _, encounters = build_encounters(seed=7, count=120)
    stats = corpus_statistics(encounters)
    assert stats["encounters"] == 120
    assert stats["flagged_encounters"] > 0
    assert set(stats["flag_counts"]) >= {
        "missing_follow_up_plan",
        "missing_lab_value",
        "similar_identifier",
        "implausible_value",
    }


def test_implausible_values_are_flagged_not_silent():
    _, encounters = build_encounters(seed=9, count=120)
    implausible = [
        e
        for e in encounters
        if "implausible_value" in e.quality_flags and e.observations
    ]
    assert implausible
    for encounter in implausible:
        assert any(o.value > 1000 for o in encounter.observations)


def test_every_encounter_has_unique_id():
    _, encounters = build_encounters(seed=3, count=120)
    ids = [e.encounter_id for e in encounters]
    assert len(ids) == len(set(ids))
