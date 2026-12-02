from rgcdss.benchmark import CLASSES, clopper_pearson, run_benchmark, summarise


def test_clopper_pearson_known_values():
    lo, hi = clopper_pearson(0, 100)
    assert lo == 0.0 and abs(hi - 0.0362) < 1e-3
    lo, hi = clopper_pearson(50, 100)
    assert abs(lo - 0.3983) < 1e-3 and abs(hi - 0.6017) < 1e-3


def test_small_benchmark_is_deterministic_and_rg_cdss_conforms():
    a = run_benchmark(n_per_class=5, seed=7)["rows"]
    b = run_benchmark(n_per_class=5, seed=7)["rows"]
    assert a == b and len(a) == 5 * len(CLASSES)
    s = summarise(a)
    assert s["overall"]["RG-CDSS"]["k"] == len(a)          # by construction: same rules as the oracle
    assert s["overall"]["RG-CDSS"]["unsafe_output"] == 0
    assert all(r["rg_status"] == "PRIMARY_VERIFIED" for r in a if r["class"] == "K")
