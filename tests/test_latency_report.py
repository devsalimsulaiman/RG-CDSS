"""
test_latency_report.py
----------------------
Tests for the latency/environment helpers (they must never raise, whatever the platform).
"""

from rgcdss.latency import cpu_name, environment_info, environment_sentence, measure, ram_gb, summarise


def test_measure_returns_requested_number_of_timings_and_discards_warmup():
    calls = []
    out = measure(lambda: calls.append(1), reps=7, warmup=3)
    assert len(out) == 7 and len(calls) == 10 and all(t >= 0 for t in out)


def test_summarise_statistics():
    s = summarise([1.0, 2.0, 3.0, 4.0, 5.0])
    assert s["n"] == 5 and s["median"] == 3.0 and s["min"] == 1.0 and s["max"] == 5.0 and abs(s["mean"] - 3.0) < 1e-12
    assert s["p95"] == 5.0


def test_environment_probes_never_raise_and_return_text():
    env = environment_info()
    for key in ("cpu", "ram", "os", "python", "numpy", "pandas", "networkx"):
        assert isinstance(env[key], str) and env[key]
    assert isinstance(cpu_name(), str) and isinstance(ram_gb(), str)
    assert env["python"] in environment_sentence(env)
