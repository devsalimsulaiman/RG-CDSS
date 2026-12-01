"""Tests for the v1.5.0 verification additions (coverage, safety-first ordering, B2 sensitivity, mutation analysis)."""
from rgcdss import mutation
from rgcdss.verification import b2_order_sensitivity, baseline_table, canonical_conformance, run_fuzz, safety_first_violations


def test_canonical_cases_conform():
    ok, total, failed = canonical_conformance()
    assert (ok, total, failed) == (12, 12, [])


def test_baseline_counts_match_manuscript_table_i():
    rows = baseline_table()
    count = lambda k, v: sum(r[k] == v for r in rows)  # noqa: E731
    assert (count("B1", "ACTIONABLE"), count("B1", "NON-ACTIONABLE")) == (1, 10)
    assert (count("B2", "ACTIONABLE"), count("B2", "NON-ACTIONABLE"), count("B2", "NONE")) == (4, 4, 3)
    assert (count("RG", "ACTIONABLE"), count("RG", "ESCALATE"), count("RG", "NON-ACTIONABLE")) == (5, 6, 0)


def test_safety_gate_always_precedes_stock_lookup():
    assert safety_first_violations(n=500) == 0


def test_balanced_generator_exercises_every_decision_state_without_violations():
    for malformed in (False, True):
        r = run_fuzz(1500, malformed, 2026, "balanced")
        assert r["violations"] == 0 and r["lexicographic_set_mismatches"] == 0
        assert all(r["status_counts"].get(s, 0) > 100 for s in ("PRIMARY_VERIFIED", "SUBSTITUTION_CANDIDATES", "CRISIS_ESCALATION"))


def test_b2_is_order_sensitive_in_scenarios_b_c_d():
    sens = {r["scenario"]: r for r in b2_order_sensitivity()}
    for k in ("Scenario B", "Scenario C", "Scenario D"):
        assert sens[k]["ACTIONABLE"] > 0 and sens[k]["NON-ACTIONABLE"] > 0


def test_unmutated_code_passes_every_mutation_check():
    assert all(mutation.unmutated_baseline(200).values())


def test_each_mutant_is_killed():
    for m in mutation.MUTANTS:
        res = mutation.run_checks(mutation.build_mutant(m), 400)
        assert not all(res.values()), m["id"]
