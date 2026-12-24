"""Local configuration storage for the AdGuard DNS CLI.

The API key is stored in a JSON file inside the user's config directory with
restrictive permissions (0600 for the file, 0700 for the directory).
"""

import json
import os
import stat
import tempfile
from pathlib import Path
from typing import Any

APP_NAME = "agdns-cli"
ENV_API_KEY = "AGDNS_API_KEY"
ENV_CONFIG_DIR = "AGDNS_CONFIG_DIR"

DEFAULT_API_URL = "https://api.adguard-dns.io"


def config_dir() -> Path:
    """Return the directory where the configuration is stored."""
    env_dir = os.environ.get(ENV_CONFIG_DIR)
    if env_dir:
        return Path(env_dir).expanduser()

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser() / APP_NAME

    return Path.home() / ".config" / APP_NAME


def config_file() -> Path:
    return config_dir() / "config.json"


_read_cache: dict[Path, tuple[int, int, dict[str, Any]]] = {}


def _read() -> dict[str, Any]:
    path = config_file()
    try:
        st = path.stat()
    except OSError:
        return {}
    cached = _read_cache.get(path)
    if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return dict(cached[2])
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    _read_cache[path] = (st.st_mtime_ns, st.st_size, dict(data))
    return dict(data)


def _write(data: dict[str, Any]) -> None:
    directory = config_dir()
    directory.mkdir(parents=True, exist_ok=True)
    try:
        directory.chmod(stat.S_IRWXU)
    except OSError:
        pass

    path = config_file()
    fd, tmp_name = tempfile.mkstemp(prefix=".config-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
        os.chmod(tmp_name, stat.S_IRUSR | stat.S_IWUSR)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise
    _read_cache.pop(path, None)


def get_api_key() -> str | None:
    """Return the API key from the environment or the local config file."""
    env_key = os.environ.get(ENV_API_KEY)
    if env_key:
        return env_key.strip()
    key = _read().get("api_key")
    if isinstance(key, str) and key.strip():
        return key.strip()
    return None


def set_api_key(api_key: str) -> None:
    data = _read()
    data["api_key"] = api_key.strip()
    _write(data)


def clear_api_key() -> None:
    data = _read()
    data.pop("api_key", None)
    _write(data)


def get_api_url() -> str:
    url = _read().get("api_url")
    if isinstance(url, str) and url.strip():
        return url.strip().rstrip("/")
    return DEFAULT_API_URL


def set_api_url(url: str) -> None:
    data = _read()
    data["api_url"] = url.strip().rstrip("/")
    _write(data)
