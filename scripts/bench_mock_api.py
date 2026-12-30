#!/usr/bin/env python3
"""HTTPS mock of the AdGuard DNS API, for benchmarking both CLIs end to end.

Serves TLS 1.3 only (the Blood client refuses anything else) with a generated, deterministic query log:
100,000 entries over five devices: about 20,000 per device, of which about 40% are blocked.
Responses are built once and cached, so the mock's own cost stays out of the client timings.
Responses are never compressed: the Blood client does not request gzip, and both clients must move the same bytes.

The time filters are accepted and ignored: every generated entry is inside the requested range.

Usage: scripts/bench_mock_api.py CERT KEY [PORT]
"""

import gzip
import json
import random
import ssl
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

API_KEY = "bench-api-key"
ENTRIES = 100_000
DOMAIN_POOL = 8_000
DEFAULT_LIMIT = 1000

DEVICES = [
    {"id": "dev111", "name": "My Phone", "dns_server_id": "srv1", "device_type": "phone", "dns_addresses": {}, "settings": {}},
    {"id": "dev222", "name": "Living Room TV", "dns_server_id": "srv1", "device_type": "tv", "dns_addresses": {}, "settings": {}},
    {"id": "dev333", "name": "my phone", "dns_server_id": "srv1", "device_type": "tablet", "dns_addresses": {}, "settings": {}},
    {"id": "dev444", "name": "Shared Device", "dns_server_id": "srv1", "device_type": "phone", "dns_addresses": {}, "settings": {}},
    {"id": "dev555", "name": "Shared Device", "dns_server_id": "srv1", "device_type": "phone", "dns_addresses": {}, "settings": {}},
]
DEVICE_IDS = [d["id"] for d in DEVICES]
CATEGORIES = ["ADS", "TRACKER", "MALWARE", "OTHER"]
STATUSES = ["REQUEST_BLOCKED", "RESPONSE_BLOCKED", "RESPONSE_ALLOWED", "REQUEST_ALLOWED"]


def build_log(rng: random.Random) -> list[dict]:
    domains = [f"host{i}.{rng.choice(['example', 'tracker', 'cdn', 'news'])}{i % 97}.net" for i in range(DOMAIN_POOL)]
    start_ms = 1_764_500_000_000
    log = []
    for i in range(ENTRIES):
        status = rng.choices(STATUSES, weights=[35, 5, 40, 20])[0]
        log.append({
            "time_millis": start_ms + i * 26_000,
            "time_iso": "2026-12-01T10:00:00Z",
            "domain": rng.choice(domains),
            "device_id": rng.choices(DEVICE_IDS, weights=[20, 20, 20, 20, 20])[0],
            "dns_server_id": "srv1",
            "category_type": rng.choice(CATEGORIES),
            "company_id": f"company{i % 40}",
            "dnssec": False,
            "client_country": "PK",
            "response_country": "US",
            "filtering_info": {
                "filtering_status": status,
                "filtering_type": "FILTER_LIST",
                "filter_id": "adguard_dns_filter",
                "filter_rule": "||example^",
                "filtering_category_id": "ADS",
                "blocked_service_id": "",
            },
        })
    return log


LOG = build_log(random.Random(20261230))


def wanted(item: dict, devices: list[str], statuses: list[str]) -> bool:
    if devices and item["device_id"] not in devices:
        return False
    return not statuses or item["filtering_info"]["filtering_status"] in statuses


def domain_stats(items: list[dict]) -> list[dict]:
    buckets: dict[str, dict] = {}
    for item in items:
        bucket = buckets.setdefault(item["domain"], {"domain": item["domain"], "value": {"queries": 0, "blocked": 0, "companies": 1}})
        bucket["value"]["queries"] += 1
        if item["filtering_info"]["filtering_status"] in ("REQUEST_BLOCKED", "RESPONSE_BLOCKED"):
            bucket["value"]["blocked"] += 1
    return sorted(buckets.values(), key=lambda s: (-s["value"]["queries"], s["domain"]))


class Store:
    """Builds every response once. Keyed by the request's path and query, so repeats cost nothing."""

    def __init__(self) -> None:
        self.cache: dict[str, bytes] = {}
        self.filtered: dict[tuple, list[dict]] = {}

    def filtered_log(self, devices: list[str], statuses: list[str]) -> list[dict]:
        key = (tuple(devices), tuple(statuses))
        if key not in self.filtered:
            self.filtered[key] = [i for i in LOG if wanted(i, devices, statuses)]
        return self.filtered[key]

    def response(self, path: str, query: dict[str, list[str]]) -> tuple[int, bytes] | None:
        key = path + "?" + "&".join(f"{k}={','.join(v)}" for k, v in sorted(query.items()))
        if key not in self.cache:
            body = self.build(path, query)
            if body is None:
                return None
            self.cache[key] = json.dumps(body, separators=(",", ":")).encode()
        return 200, self.cache[key]

    def build(self, path: str, query: dict[str, list[str]]):
        def first(name: str, default: str = "") -> str:
            return (query.get(name) or [default])[0]

        limit = int(first("limit", str(DEFAULT_LIMIT)) or DEFAULT_LIMIT)
        cursor = first("cursor")
        page = int(cursor[1:]) if cursor.startswith("p") or cursor.startswith("s") else 1

        if path == "/oapi/v2/devices":
            needle = first("search").lower()
            items = [d for d in DEVICES if not needle or needle in d["name"].lower() or d["id"] == first("search")]
            return {"items": items, "navigation": {}}

        if path == "/oapi/v1/query_log":
            items = self.filtered_log(query.get("devices", []), query.get("statuses", []))
            total = max(1, -(-len(items) // limit))
            chunk = items[(page - 1) * limit: page * limit]
            pages = []
            if chunk:
                pages.append({"current": True, "page_number": page, "page_cursor": f"p{page}"})
                if page < total:
                    pages.append({"current": False, "page_number": page + 1, "page_cursor": f"p{page + 1}"})
            return {"items": chunk, "pages": pages}

        if path == "/oapi/v1/stats/domains":
            stats = domain_stats(self.filtered_log(query.get("devices", []), []))
            chunk = stats[(page - 1) * limit: page * limit]
            nav = {"next": {"page_cursor": f"s{page + 1}"}} if page * limit < len(stats) else {}
            return {"stats": chunk, "navigation": nav}

        return None


STORE = Store()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args) -> None:  # keep the benchmark output clean
        pass

    def _send(self, status: int, body: bytes, gzipped: bool) -> None:
        if gzipped:
            body = gzip.compress(body, compresslevel=6)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if gzipped:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parts = urlsplit(self.path)
        if self.headers.get("Authorization") != f"ApiKey {API_KEY}":
            self._send(401, b"{}", False)
            return
        result = STORE.response(parts.path, parse_qs(parts.query, keep_blank_values=False))
        if result is None:
            self._send(404, b'{"message":"not found"}', False)
            return
        status, body = result
        self._send(status, body, False)


def main() -> None:
    cert, key = sys.argv[1], sys.argv[2]
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 8443
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(cert, key)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    print(f"mock AdGuard DNS API on https://127.0.0.1:{port} ({len(LOG)} log entries)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
