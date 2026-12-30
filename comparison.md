# Python vs Blood: agdns comparison

A snapshot of one benchmark run. It is refreshed only when the maintainer asks, by dispatching the CI
workflow's `Python vs Blood` job (`gh workflow run ci.yml --ref <branch>`).

- Run: GitHub Actions run 52702995466 (manual dispatch), `ubuntu-26.04`, commit `c6d1818`.
  Later commits changed only CI and packaging, not the Blood sources measured here.
- Python: the reference `agdns/` package, run with the runner's `python3`.
- Blood: the v0.0.27 release build (`--lto thin --opt 3`) for offline commands.
  For the API path, the benchmark build of the same source. The one difference: its transport policy
  allows the loopback address, so it can reach the local mock. The shipped binary keeps the fail-closed default.
- Method: one untimed warm-up run, then 60 timed runs per offline command and 10 per API command.
  Times are wall-clock per process. Memory is the median peak RSS.

## Startup and error paths (offline)

| Command | Python median | Blood median | Python p95 | Blood p95 | Python RSS | Blood RSS |
|---|---:|---:|---:|---:|---:|---:|
| `config show` | 55.9 ms | 0.4 ms | 57.1 ms | 0.5 ms | 22.3 MiB | 17.6 MiB |
| no arguments (help screen) | 56.2 ms | 0.4 ms | 57.6 ms | 0.5 ms | 22.3 MiB | 17.6 MiB |
| `devices` without a key (error path) | 55.2 ms | 0.4 ms | 56.4 ms | 0.5 ms | 22.3 MiB | 17.6 MiB |
| bad option (parse error path) | 55.6 ms | 0.4 ms | 56.4 ms | 0.5 ms | 22.3 MiB | 17.6 MiB |

Process start-up dominates these commands. Blood starts about 140× faster here.

## API path (local HTTPS mock, TLS 1.3)

Mock: 100,000 generated log entries over five devices. Both clients receive identity-encoded responses
(the Blood client does not request gzip), so both move the same bytes. Each command ran 10 times.

| Command | Python median | Blood median | Python p95 | Blood p95 | Python RSS | Blood RSS |
|---|---:|---:|---:|---:|---:|---:|
| `devices` | 103.2 ms | 43.0 ms | 104.0 ms | 43.8 ms | 27.0 MiB | 17.7 MiB |
| `blocked "My Phone" --days 30` (about 8,000 blocked entries) | 221.2 ms | 135.6 ms | 227.6 ms | 138.8 ms | 41.7 MiB | 24.1 MiB |
| `blocked --summary --format json` | 301.8 ms | 177.9 ms | 315.1 ms | 180.2 ms | 34.1 MiB | 33.5 MiB |
| `blocklist "My Phone" --days 30` (about 7,300 domains) | 316.5 ms | 315.5 ms | 364.7 ms | 338.7 ms | 33.5 MiB | 33.5 MiB |

Reading these numbers:

- On the API path, Blood is about 1.5× to 2.4× faster where it differs, and the blocklist command is a tie.
  The gain is much smaller than the start-up gap, because the time goes to TLS, HTTP, and JSON work.
- Output parity: `devices` and `blocklist` produce the same output. The `blocked` outputs differ in
  formatting, so they are not byte-identical. Exit codes match in every row.
- The mock does not model real network latency. The real API is slower, so these numbers only compare the two clients.

## Size and source

| Measure | Python | Blood |
|---|---:|---:|
| Executable on disk | 7294 KiB (interpreter) | 2230 KiB (native binary) |
| Runtime needed | 67.4 MiB (interpreter + stdlib) | none beyond the binary and libc |
| Source files | 5 `.py` | 6 `.blood` |
| Source lines (blank lines excluded, tests included) | 866 | 1312 |
| Branch-like tokens (rough) | 219 | 571 |

Blood is not smaller in source. The 2–4× reduction in lines and branches is not reached: Blood has more
lines and branches than the Python reference. The branch counts are rough token counts, not like-for-like.

## Not measured

- Real API latency, retries and back-off under 429 or 5xx responses, and gzip decoding.
- `blocked --url-only`: the Python reference has no such option, so there is nothing to compare.
