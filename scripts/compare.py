#!/usr/bin/env python3
"""Compare the Python agdns CLI with the Blood binary.

Offline scenarios (start-up, error paths, help) run the production binary. API scenarios run against a
local HTTPS mock of the AdGuard DNS API (scripts/bench_mock_api.py) and need the benchmark build of the
Blood binary: the same program with its transport policy changed to allow the loopback address, so the
shipped binary keeps its fail-closed default. Peak RSS comes from os.wait4, which reports the child's rusage.

Usage: scripts/compare.py BINARY [--bench-binary BENCH] [--api-url URL] [--runs N]
"""

import argparse
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_KEY = "bench-api-key"

# Offline scenarios: each runs the same arguments through both implementations.
OFFLINE = [
    ("config show", ["config", "show"]),
    ("no arguments (help screen)", []),
    ("devices without a key (error path)", ["devices"]),
    ("bad option (parse error path)", ["devices", "--format", "xml"]),
]

# API scenarios against the mock. "My Phone" has about 20,000 log entries, of which about 8,000 are blocked.
API = [
    ("devices", ["devices"]),
    ("blocked \"My Phone\" --days 30 (about 8,000 blocked entries)", ["blocked", "My Phone", "--days", "30"]),
    ("blocked --summary --format json", ["blocked", "My Phone", "--days", "30", "--summary", "--format", "json"]),
    ("blocklist \"My Phone\" --days 30 (about 7,300 domains)", ["blocklist", "My Phone", "--days", "30"]),
]


def measure(argv, env, runs, cwd=ROOT):
    """Time `runs` launches after one untimed warm-up. Returns medians, p95, the last output and exit code."""
    subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    times, rss = [], []
    last_out, last_rc = b"", 0
    for _ in range(runs):
        start = time.perf_counter()
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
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


def row(label, p, b):
    same_out = "yes" if p["out"] == b["out"] else "no"
    same_rc = "yes" if p["rc"] == b["rc"] else "no"
    return (
        f"| `{label}` | {p['median_ms']:.1f} ms | {b['median_ms']:.1f} ms | {p['p95_ms']:.1f} ms | "
        f"{b['p95_ms']:.1f} ms | {p['rss_kib'] / 1024:.1f} MiB | {b['rss_kib'] / 1024:.1f} MiB | {same_out} | {same_rc} |"
    )


TABLE_HEADER = [
    "| Command | Python median | Blood median | Python p95 | Blood p95 | Python RSS | Blood RSS | Same output | Same exit |",
    "|---|---:|---:|---:|---:|---:|---:|:-:|:-:|",
]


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
    return sum(1 for p in paths for line in open(p, encoding="utf-8") if line.strip())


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


def api_section(py, bench, api_url, runs, config_dir, env):
    """Preflight both clients against the mock, then time the API scenarios."""
    work = tempfile.mkdtemp(prefix="agdns-bench-work-")
    api_env = {**env, "AGDNS_API_KEY": API_KEY, "AGDNS_CONFIG_DIR": config_dir}
    subprocess.run([py, "-m", "agdns", "config", "set-url", api_url], cwd=ROOT, env=api_env, check=True,
                   stdout=subprocess.DEVNULL)
    for label, cmd in (("Python", [py, "-m", "agdns"]), ("Blood", [str(bench)])):
        check = subprocess.run([*cmd, "devices"], cwd=work, env=api_env, capture_output=True, text=True)
        if check.returncode != 0 or "My Phone" not in check.stdout:
            raise SystemExit(f"preflight failed for {label}: exit {check.returncode}\n{check.stdout}{check.stderr}")

    lines = ["", "## API path (local HTTPS mock, TLS 1.3)", "",
             f"Mock: 100,000 generated log entries over five devices, identity-encoded for both clients. Runs per command: {runs}. "
             "Blood runs the benchmark build (same source, transport policy allows the loopback address).", ""]
    lines += TABLE_HEADER
    for label, args in API:
        p = measure([py, "-m", "agdns", *args], api_env, runs, cwd=work)
        b = measure([str(bench), *args], api_env, runs, cwd=work)
        lines.append(row(label, p, b))
    shutil.rmtree(work, ignore_errors=True)
    return lines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("--bench-binary", type=Path)
    parser.add_argument("--api-url")
    parser.add_argument("--runs", type=int, default=60)
    parser.add_argument("--api-runs", type=int, default=10)
    args = parser.parse_args()
    binary = args.binary.resolve()
    runs = args.runs
    py = sys.executable
    config_dir = tempfile.mkdtemp(prefix="agdns-bench-")
    env = {"PATH": os.environ.get("PATH", ""), "AGDNS_CONFIG_DIR": config_dir, "PYTHONPATH": str(ROOT),
           "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}

    lines = ["## Python vs Blood (offline commands)\n",
             f"Runs per command: {runs}. Times are wall-clock per process; memory is peak RSS (median).\n"]
    lines += TABLE_HEADER
    for label, cmd in OFFLINE:
        lines.append(row(label, measure([py, "-m", "agdns", *cmd], env, runs), measure([str(binary), *cmd], env, runs)))

    if args.api_url:
        if not args.bench_binary:
            raise SystemExit("--api-url needs --bench-binary")
        lines += api_section(py, args.bench_binary.resolve(), args.api_url, args.api_runs, config_dir, env)

    shutil.rmtree(config_dir, ignore_errors=True)

    py_src = sorted((ROOT / "agdns").glob("*.py"))
    blood_src = sorted(p for p in ROOT.glob("*.blood") if p.name != "package.blood")
    interp = Path(os.path.realpath(py))
    libpy = [Path(l) for l in subprocess.run(["ldd", str(interp)], capture_output=True, text=True).stdout.split()
             if l.startswith("/") and "libpython" in l]
    stdlib = Path(subprocess.run([py, "-c", "import sysconfig;print(sysconfig.get_paths()['stdlib'])"],
                                 capture_output=True, text=True).stdout.strip())
    py_footprint = interp.stat().st_size + sum(p.stat().st_size for p in libpy if p.exists()) + dir_size(stdlib)

    lines += ["", "## Size and source", ""]
    lines += ["| Measure | Python | Blood |", "|---|---:|---:|",
              f"| Executable on disk | {interp.stat().st_size / 1024:.0f} KiB (interpreter) | {binary.stat().st_size / 1024:.0f} KiB (native binary) |",
              f"| Runtime needed to run it | {py_footprint / 1048576:.1f} MiB (interpreter + stdlib) | none beyond the binary and libc |",
              f"| Source files | {len(py_src)} `.py` | {len(blood_src)} `.blood` |",
              f"| Source lines (blank lines excluded, tests included) | {loc(py_src)} | {loc(blood_src)} |",
              f"| Branch-like tokens (rough) | {branch_constructs(py_src)} | {branch_constructs(blood_src)} |"]
    report = "\n".join(lines) + "\n"
    print(report)
    (ROOT / "benchmark-results.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
