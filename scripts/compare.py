#!/usr/bin/env python3
"""Compare the Python agdns CLI with the Blood binary: start-up time, peak memory, output parity and sizes.

Only offline commands are timed: the CI runner has no AdGuard API key, and the Blood HTTP client refuses
plain http:// and private addresses, so a local mock server cannot serve it. API-path speed is not measured.

Usage: scripts/compare.py bin/agdns [runs]
"""

import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Each scenario runs the same arguments through both implementations.
SCENARIOS = [
    ("config show", ["config", "show"]),
    ("config show --format json", ["config", "show", "--format", "json"]),
    ("devices without a key (error path)", ["devices"]),
    ("bad option (parse error path)", ["devices", "--format", "xml"]),
]


def measure(argv, env, runs):
    """Time `runs` launches. Peak RSS comes from os.wait4, which reports the child's own rusage."""
    times, rss = [], []
    last_out, last_rc = b"", 0
    for _ in range(runs):
        start = time.perf_counter()
        proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = proc.stdout.read()
        _, status, usage = os.wait4(proc.pid, 0)
        times.append(time.perf_counter() - start)
        rss.append(usage.ru_maxrss)
        last_out, last_rc = out, os.waitstatus_to_exitcode(status)
    times.sort()
    p95 = times[min(len(times) - 1, int(len(times) * 0.95))]
    return {
        "median_ms": statistics.median(times) * 1000,
        "p95_ms": p95 * 1000,
        "rss_kib": statistics.median(rss),
        "rc": last_rc,
        "out": last_out,
    }


def dir_size(path):
    total = 0
    for dirpath, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                pass
    return total


def loc(paths):
    lines = 0
    for p in paths:
        lines += sum(1 for line in open(p, encoding="utf-8") if line.strip())
    return lines


def branch_constructs(paths):
    """Rough count of branching keywords and operators. Same tokens in both languages, so it is a trend only."""
    tokens = ("if ", "elif ", "else", "for ", "while ", "match ", "?", "??", "&&", "||", " and ", " or ")
    n = 0
    for p in paths:
        for line in open(p, encoding="utf-8"):
            stripped = line.strip()
            if stripped.startswith(("#", "//", "///")):
                continue
            n += sum(stripped.count(t) for t in tokens)
    return n


def main():
    binary = Path(sys.argv[1] if len(sys.argv) > 1 else "bin/agdns").resolve()
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    py = sys.executable
    config_dir = tempfile.mkdtemp(prefix="agdns-bench-")
    env = {"PATH": os.environ.get("PATH", ""), "AGDNS_CONFIG_DIR": config_dir, "PYTHONPATH": str(ROOT),
           "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    lines = []
    lines.append("## Python vs Blood (offline commands)\n")
    lines.append(f"Runs per command: {runs}. Times are wall-clock per process; memory is peak RSS (median).\n")
    lines.append("| Command | Python median | Blood median | Python p95 | Blood p95 | Python RSS | Blood RSS | Same output | Same exit |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|:-:|:-:|")
    for label, args in SCENARIOS:
        p = measure([py, "-m", "agdns", *args], env, runs)
        b = measure([str(binary), *args], env, runs)
        same_out = "yes" if p["out"] == b["out"] else "no"
        same_rc = "yes" if p["rc"] == b["rc"] else "no"
        lines.append(
            f"| `{label}` | {p['median_ms']:.1f} ms | {b['median_ms']:.1f} ms | {p['p95_ms']:.1f} ms | "
            f"{b['p95_ms']:.1f} ms | {p['rss_kib'] / 1024:.1f} MiB | {b['rss_kib'] / 1024:.1f} MiB | {same_out} | {same_rc} |"
        )
    shutil.rmtree(config_dir, ignore_errors=True)

    py_src = sorted((ROOT / "agdns").glob("*.py"))
    blood_src = sorted(p for p in ROOT.glob("*.blood") if p.name != "package.blood")
    interp = Path(os.path.realpath(py))
    libpy = [Path(l) for l in subprocess.run(["ldd", str(interp)], capture_output=True, text=True).stdout.split()
             if l.startswith("/") and "libpython" in l]
    stdlib = Path(subprocess.run([py, "-c", "import sysconfig;print(sysconfig.get_paths()['stdlib'])"],
                                 capture_output=True, text=True).stdout.strip())
    py_footprint = interp.stat().st_size + sum(p.stat().st_size for p in libpy if p.exists()) + dir_size(stdlib)

    lines.append("\n## Size and source\n")
    lines.append("| Measure | Python | Blood |")
    lines.append("|---|---:|---:|")
    lines.append(f"| Executable on disk | {interp.stat().st_size / 1024:.0f} KiB (interpreter) | {binary.stat().st_size / 1024:.0f} KiB (native binary) |")
    lines.append(f"| Runtime needed to run it | {py_footprint / 1048576:.1f} MiB (interpreter + stdlib) | none beyond the binary and libc |")
    lines.append(f"| Source files | {len(py_src)} `.py` | {len(blood_src)} `.blood` |")
    lines.append(f"| Source lines (blank lines excluded, tests included) | {loc(py_src)} | {loc(blood_src)} |")
    lines.append(f"| Branch-like tokens (rough) | {branch_constructs(py_src)} | {branch_constructs(blood_src)} |")
    report = "\n".join(lines) + "\n"
    print(report)
    out = ROOT / "benchmark-results.md"
    out.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
