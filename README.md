# agdns

`agdns` is a command-line client for the [AdGuard DNS API](https://adguard-dns.io/kb/private-dns/api/overview/).
It is written in [Blood](https://blood-lang.org/) and builds to one native Linux x86-64 binary with no runtime dependencies.

- `blocklist` prints the distinct blocked domains for one or more devices, one per line. Use it to build hosts-style blocklists.
- `blocked` lists every blocked query with its time, domain, rule, and status. Use it to investigate short time ranges.
- `devices` lists the devices on your account and their IDs.

The API key is stored in a file readable only by you (mode `0600`). Requests use HTTPS with TLS 1.3.

## Requirements

- Linux x86-64 with glibc 2.27 or newer
- Blood 0.0.27 (pinned in `package.blood`)
- Clang 16 or newer and `lld`, for the release build
- A CPU with AVX2, or build with `BLOOD_CPU=generic`
- An AdGuard DNS account with an API key

## Install

### From source

Install the pinned Blood toolchain. Check the installer before you run it:

```sh
curl -fsSLo blood-install.sh https://raw.githubusercontent.com/anomalyco/blood/v0.0.27/tools/install/install.sh
echo "29e42b571c5a519500dd65a94a285d20ade25f9a953f78c935f139309b526251  blood-install.sh" | sha256sum -c -
sh blood-install.sh
export PATH="$HOME/.blood/bin:$PATH"
```

Then build from a checkout of this repository:

```sh
blood pkg fetch
blood build --release --lto thin --opt 3 -o agdns
sudo install -Dm755 agdns /usr/local/bin/agdns
```

For a binary that runs on any x86-64 CPU, add `BLOOD_CPU=generic` before `blood build`.

### Arch Linux

`packaging/arch/PKGBUILD` builds the package with the same pinned toolchain and installs it as `/usr/bin/agdns`.
It downloads the `v2.0.0` tag, so run it after that tag is published:

```sh
cd packaging/arch
makepkg -si
```

## Setup

Create an API key in the AdGuard DNS dashboard under *User preferences*, then *API keys*. Save it:

```sh
agdns login               # prompts for the key, checks it, and saves it
agdns config show         # shows where the key came from and the API URL
```

`login` hides what you type. If the terminal cannot hide input, `login` stops and does not save anything.
In that case, pipe the key in:

```sh
printf '%s\n' "$KEY" | agdns login
agdns login --no-verify   # save the key without a test request
```

The key is saved in `~/.config/agdns-cli/config.json`. Set `AGDNS_CONFIG_DIR` or `XDG_CONFIG_HOME` to change the directory.
`AGDNS_API_KEY` overrides the saved key.

## Usage

```sh
# Devices and their IDs
agdns devices
agdns devices --search phone
agdns devices --format json

# Blocked domains: one per line, deduplicated (default: last 30 days)
agdns blocklist "My Phone" > myphone-blocklist.txt
agdns blocklist "My Phone" --days 7
agdns blocklist "My Phone" "Living Room TV"           # several devices, merged

# Blocked queries with timestamps and rules
agdns blocked "My Phone"
agdns blocked "My Phone" --since 2026-05-01 --until 2026-05-31
agdns blocked "My Phone" --search ads.               # domains that contain "ads."
agdns blocked "My Phone" --max-records 500
agdns blocked "My Phone" --summary                   # totals by category and by domain
agdns blocked "My Phone" --format json > blocked.json
agdns blocked "My Phone" --url-only                  # unique domains to ./blocked-urls.txt

# Use a device ID instead of a name
agdns blocklist dev111
```

### Device names

A name matches a device ID first, then the exact name, then the name ignoring case.
If a name matches more than one device, `agdns` lists the candidates and stops. Use the device ID to choose one.

### Time ranges

`--days`, `--since`, and `--until` work the same way on `blocklist` and `blocked`.

- `--days N` looks back N days from now. N must be 1 or more.
- `--since` and `--until` accept `YYYY-MM-DD`, an ISO 8601 timestamp (`2026-05-01T10:00:00Z`), or epoch seconds.
- A bare date means midnight UTC.
- The start must not be later than the end.

## Commands

| Command | Description |
| --- | --- |
| `agdns devices` | List devices. Options: `--search`, `--format text\|json` |
| `agdns blocklist <device>...` | Deduplicated blocked domains, one per line |
| `agdns blocked <device>...` | Blocked queries with detail |
| `agdns login` | Save an API key after checking it |
| `agdns config show` | Show the config file, the API URL, and where the key came from |
| `agdns config set-key <key>` | Save an API key |
| `agdns config set-url <url>` | Use another API base URL. It must start with `https://` |
| `agdns config clear-key` | Remove the saved API key |

Options that a command does not use are an error, so a flag is never ignored silently.

### `blocklist` options

| Option | Default | Description |
| --- | --- | --- |
| `--days N` | `30` | Look back N days |
| `--since`, `--until` | | Explicit time range |
| `--page-size N` | `1000` | Entries per API request, 1 to 1000 |

`blocklist` reads the per-domain statistics endpoint, so it fetches much less than `blocked`.

### `blocked` options

| Option | Default | Description |
| --- | --- | --- |
| `--days N` | `30` | Look back N days |
| `--since`, `--until` | | Explicit time range |
| `--status S` | `REQUEST_BLOCKED`, `RESPONSE_BLOCKED` | Include only this status. Repeat to add more. Others: `REQUEST_ALLOWED`, `RESPONSE_ALLOWED`, `MODIFIED`, `NONE` |
| `--search TEXT` | | Keep domains that contain TEXT |
| `--max-records N` | no limit | Stop after N entries |
| `--page-size N` | `1000` | Entries per API request, 1 to 1000 |
| `--summary` | off | Add totals by category and by domain. JSON output also has totals by status |
| `--url-only` | off | Write unique blocked domains to `blocked-urls.txt` in the current directory. Cannot be combined with `--summary` or `--format` |
| `--format table\|json` | `table` | Output format |

`--url-only` writes to a temporary file and renames it when the run finishes. If the run fails, the earlier file is left unchanged.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | Runtime error, such as a missing key, an API error, or a network failure |
| `2` | Invalid command line |

## API

Every request sends `Authorization: ApiKey <key>`. Pass `--account-id ID` before the command to use a specific account.
It is sent as `X-Account-Id`.

- `GET /oapi/v2/devices` resolves device names to IDs.
- `GET /oapi/v1/stats/domains` returns per-domain counts. `blocklist` uses the entries with `blocked > 0`.
- `GET /oapi/v1/query_log` returns the query log for a time range. `blocked` uses it.

`agdns` retries connection errors, HTTP 429, and HTTP 5xx responses. It makes up to three attempts in total. It honours `Retry-After`,
as seconds or as an HTTP date, and waits at most 60 seconds.

## Security

- The client refuses plain `http://` and private IP addresses.
- The TLS layer (`tls.Unaudited`) is pre-alpha, has not been audited, and does not check certificate revocation.
  Review it before you rely on it for sensitive traffic.

## Development

```sh
blood check && blood lint && blood test     # type check, lint, unit tests
blood build --release --lto thin --opt 3 -o bin/agdns
scripts/smoke.sh bin/agdns                  # runs the binary without network access
scripts/check-version.sh                    # every copy of the version must match
```

`make check`, `make test`, `make build`, and `make smoke` run the same steps.
CI runs them on every push and pull request, along with `bandage` and `zizmor`, and builds the Arch package.
