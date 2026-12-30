# Python vs Blood: agdns comparison

Snapshot of one run. Refreshed only when the maintainer asks, by dispatching the CI workflow's
`Python vs Blood` job (`gh workflow run ci.yml --ref <branch>`).

- Run: GitHub Actions run 52700068538 (manual dispatch), on `ubuntu-26.04`
- Blood: v0.0.27 release build with `--lto thin --opt 3`, built from commit `8fd9ad3`
- Python: the reference `agdns/` package, run with the runner's `python3`
- Method: 60 runs per command, offline commands only (no API calls). Times are wall-clock per process.
  Memory is peak RSS (median).

## Speed and memory

| Command | Python median | Blood median | Python p95 | Blood p95 | Python RSS | Blood RSS |
|---|---:|---:|---:|---:|---:|---:|
| `config show` | 78.8 ms | 0.8 ms | 82.0 ms | 0.9 ms | 22.1 MiB | 14.9 MiB |
| no arguments (help screen) | 79.9 ms | 0.7 ms | 86.1 ms | 0.8 ms | 22.1 MiB | 14.9 MiB |
| `devices` without a key (error path) | 79.0 ms | 0.7 ms | 84.9 ms | 0.8 ms | 22.1 MiB | 14.9 MiB |
| bad option (parse error path) | 77.0 ms | 0.7 ms | 80.6 ms | 0.8 ms | 22.1 MiB | 14.9 MiB |

Blood is about 100x faster per process here. Most of the Python time is interpreter startup.
The API path was not measured: there is no local mock server, and Blood refuses plain `http://`.

## Size and source

| Measure | Python | Blood |
|---|---:|---:|
| Executable on disk | 7294 KiB (interpreter) | 2213 KiB (native binary) |
| Runtime needed | 67.4 MiB (interpreter + stdlib) | none beyond the binary and libc |
| Source files | 5 `.py` | 6 `.blood` |
| Source lines (blank lines excluded, tests included) | 866 | 1286 |
| Branch-like tokens (rough) | 219 | 557 |

Blood is not yet smaller in source. The 2–4x reduction in lines and branches has not been reached.
The branch counts are rough token counts, not like-for-like measurements.

## Output differences

- No arguments: Python prints argparse's usage text. Blood prints its own help screen. Both exit 0.
- Bad option: the wording differs. Both exit 2.
- `config show`: the output matches. Both print the same three lines.

## Known gaps

- Source size and branch count are still above the Python reference.
- The API path is not benchmarked (no mock server).
