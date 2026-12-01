"""
rgcdss/latency.py
-----------------
Reproducible latency measurement helpers for the RG-CDSS reference implementation.

What is timed: ONE complete decision cycle = one call of run_algorithm_2(), which internally performs the
tri-state Safety_Gate checks, Algorithm 1 for every evaluated pathway, scoring, ranking and construction
of the rejection log. NOT timed: Streamlit rendering, FHIR Bundle serialisation, disk I/O, network I/O.
The timing loop is single-threaded and uses time.perf_counter_ns(). Results are machine-specific and are
not deployment-performance guarantees.
"""

from __future__ import annotations

import ctypes
import platform
import statistics
import subprocess
import time
from typing import Callable, Dict, List


def _run(cmd: List[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()


def cpu_name() -> str:
    """Best-effort marketing name of the CPU (falls back to platform.processor())."""
    try:
        system = platform.system()
        if system == "Windows":
            out = _run(["powershell", "-NoProfile", "-Command",
                        "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"])
            if out:
                return " ".join(out.split())
            lines = [x.strip() for x in _run(["wmic", "cpu", "get", "name"]).splitlines() if x.strip()]
            if len(lines) > 1:
                return " ".join(lines[1].split())
        elif system == "Linux":
            with open("/proc/cpuinfo", encoding="utf-8") as fh:
                for line in fh:
                    if line.lower().startswith("model name"):
                        return " ".join(line.split(":", 1)[1].split())
        elif system == "Darwin":
            out = _run(["sysctl", "-n", "machdep.cpu.brand_string"])
            if out:
                return out
    except Exception:  # noqa: BLE001 - never fail a report because of a probe
        pass
    return platform.processor() or "unknown CPU (record manually)"


def ram_gb() -> str:
    """Best-effort installed physical memory in GB (rounded), or 'unknown'."""
    try:
        system = platform.system()
        if system == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))  # type: ignore[attr-defined]
            return f"{round(stat.ullTotalPhys / 1024**3)} GB"
        if system == "Linux":
            with open("/proc/meminfo", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("MemTotal"):
                        return f"{round(int(line.split()[1]) / 1024**2)} GB"
        if system == "Darwin":
            return f"{round(int(_run(['sysctl', '-n', 'hw.memsize'])) / 1024**3)} GB"
    except Exception:  # noqa: BLE001
        pass
    return "unknown"


def os_name() -> str:
    system = platform.system()
    try:
        if system == "Windows":
            build = int(platform.version().split(".")[2])
            return f"Windows {'11' if build >= 22000 else platform.release()} (build {build})"
    except Exception:  # noqa: BLE001
        pass
    return f"{system} {platform.release()}"


def _version(module: str) -> str:
    try:
        return __import__(module).__version__
    except Exception:  # noqa: BLE001
        return "not installed"


def environment_info() -> Dict[str, str]:
    return {
        "cpu": cpu_name(), "ram": ram_gb(), "os": os_name(), "python": platform.python_version(),
        "numpy": _version("numpy"), "pandas": _version("pandas"), "networkx": _version("networkx"),
    }


def measure(fn: Callable[[], object], reps: int, warmup: int = 0) -> List[float]:
    """Calls fn() `warmup` times (discarded) and then `reps` times; returns per-call times in ms."""
    for _ in range(warmup):
        fn()
    out: List[float] = []
    for _ in range(reps):
        t0 = time.perf_counter_ns()
        fn()
        out.append((time.perf_counter_ns() - t0) / 1e6)
    return out


def summarise(times_ms: List[float]) -> Dict[str, float]:
    ts = sorted(times_ms)
    n = len(ts)
    return {
        "n": n, "mean": statistics.fmean(ts), "sd": statistics.pstdev(ts) if n > 1 else 0.0,
        "median": statistics.median(ts), "p95": ts[min(n - 1, int(0.95 * n))], "min": ts[0], "max": ts[-1],
    }


def environment_sentence(env: Dict[str, str]) -> str:
    return (f"{env['cpu']}, {env['ram']} RAM, {env['os']}, Python {env['python']} "
            f"(NumPy {env['numpy']}, pandas {env['pandas']}, NetworkX {env['networkx']})")
