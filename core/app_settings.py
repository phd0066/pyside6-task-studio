# -*- coding: utf-8 -*-
import copy
import json
import os
import shutil
import tempfile
import threading
from typing import Any

from utils.tools import cross_process_file_lock, get_app_root_dir, sanitize_filename

DEFAULT_SETTINGS: dict[str, Any] = {
    "active_project": "DemoEval",
    "output": {
        "base_dir": "",
        "folder_prefix": "【少年】活动文件夹",
    },
    "vpn": {
        "mode": "direct",          # "direct" (直连/TUN) | "local_proxy" (本地/局域网代理)
        "protocol": "socks5",      # "socks5" | "socks5h" | "http" | "https"
        "host": "127.0.0.1",
        "port": 7890,
        "username": "",
        "password": "",
        "rdns": True,
        "patch_socket": False,     # 仅部分底层 socket/websocket 需要时开启
        "auto_apply_on_start": False,
    },
    "proxy": {
        "dynamic_provider": "tunnel",  # "tunnel" | "api" | "pool" | "direct_proxy"
        "api_url": "",
        "api_scheme": "http",
        "api_use_vpn": False,
        "direct_proxy": "",
        "pool_file": "",
        "pool_strategy": "round_robin",  # "round_robin" | "random"
        "tunnel": {
            "scheme": "http",
            "gateway": "",
            "port": 0,
            "channel": "",
            "password": "",
            "proxy_type": "residential_lite",
            "sticky_minutes": 10,
            "countries": ["GB", "DE", "FR", "NL", "JP", "SG", "AU", "CA"],
            "username_template": "{channel}-{proxy_type}-country_{country}-r_{sticky}m-s_{session}",
            "ttl_seconds": 510,
        },
        "probe_exit_ip": True,
        "ip_check_urls": [
            "https://api.ipify.org?format=json",
            "https://ifconfig.me/ip",
        ],
    },
    "runtime": {
        "max_threads_limit": 200,
        "batch_dispatch_size": 5,
        "batch_dispatch_interval_ms": 300,
        "log_max_blocks": 1000,
        "auto_clear_log_every": 0,
        "loop_cycle_seconds": 10860,
        "gc_gen1_interval_ms": 60000,
        "gc_gen2_every_ticks": 10,
    },
    "ui_state": {
        "thread_count": "",
        "register_num": "",
        "code_retry": "",
        "captcha_api_key": "",
        "proxy_input": "",
        "proxy_radio": None,       # 0=直连, 1=虚拟, 2=动态
        "random_password": None,
        "last_open_dir": "",
        "studio_theme": "aurora",
        "meteor_shower": True,
    },
    "ui_state_by_project": {},     # per-project invite_code / transfer_value / worker_type_index
    "save_rules": {},   # optional custom step -> list of {"file": str, "fields": [str]}
    "projects": {},     # optional project overrides (ui_file, task_registry)
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep merge override dictionary into a copy of base dictionary."""
    result = copy.deepcopy(base)
    if not isinstance(override, dict):
        return result
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


class AppSettingsManager:
    """Thread-safe persistent JSON configuration manager for the whole tool."""

    def __init__(self, path: str | None = None):
        self._lock = threading.RLock()
        self.path = os.path.abspath(path or os.path.join(get_app_root_dir(), "app_settings.json"))
        self._data: dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def _lock_file_path(self) -> str:
        return self.path + ".lock"

    def set_path(self, path: str) -> dict[str, Any]:
        """Switch settings file path and reload configuration."""
        with self._lock:
            self.path = os.path.abspath(path)
            return self.load()

    def _read_from_disk_unlocked(self) -> dict[str, Any]:
        if not os.path.exists(self.path):
            return copy.deepcopy(DEFAULT_SETTINGS)

        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if not isinstance(loaded, dict):
                raise ValueError("Settings root must be a JSON object")
            return _deep_merge(DEFAULT_SETTINGS, loaded)
        except Exception:
            bak_path = f"{self.path}.bak"
            try:
                shutil.copy2(self.path, bak_path)
            except OSError:
                pass
            return copy.deepcopy(DEFAULT_SETTINGS)

    def _write_to_disk_unlocked(self, data: dict[str, Any]) -> None:
        target_dir = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(target_dir, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            prefix=".app_settings_", suffix=".tmp", dir=target_dir
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            os.replace(tmp_path, self.path)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

    def load(self) -> dict[str, Any]:
        """Load settings from disk, deep-merging with DEFAULT_SETTINGS."""
        with self._lock:
            if os.path.exists(self.path):
                with cross_process_file_lock(self._lock_file_path()):
                    self._data = self._read_from_disk_unlocked()
            else:
                self._data = copy.deepcopy(DEFAULT_SETTINGS)
            return copy.deepcopy(self._data)

    def save(self) -> None:
        """Atomically persist settings JSON to disk under cross-process lock."""
        with self._lock:
            with cross_process_file_lock(self._lock_file_path()):
                self._write_to_disk_unlocked(self._data)

    def get(self, section: str, key: str | None = None, default: Any = None) -> Any:
        """Read a top-level key/section or a nested key inside a section."""
        with self._lock:
            sec = self._data.get(section)
            if key is None:
                return copy.deepcopy(sec) if sec is not None else copy.deepcopy(default)
            if isinstance(sec, dict):
                val = sec.get(key)
                return copy.deepcopy(val) if val is not None else copy.deepcopy(default)
            return copy.deepcopy(default)

    def get_section(self, section: str) -> dict[str, Any]:
        """Return a deep copy of a dictionary section."""
        with self._lock:
            val = self._data.get(section)
            if isinstance(val, dict):
                return copy.deepcopy(val)
            default_sec = DEFAULT_SETTINGS.get(section)
            return copy.deepcopy(default_sec) if isinstance(default_sec, dict) else {}

    def get_all(self) -> dict[str, Any]:
        """Return a deep copy of all settings."""
        with self._lock:
            return copy.deepcopy(self._data)

    def update_section(self, section: str, values: dict[str, Any], persist: bool = True) -> dict[str, Any]:
        """Deep-merge values into a section; merges against latest disk state when persisting."""
        with self._lock:
            if persist:
                with cross_process_file_lock(self._lock_file_path()):
                    base_data = (
                        self._read_from_disk_unlocked()
                        if os.path.exists(self.path)
                        else copy.deepcopy(self._data)
                    )
                    curr = base_data.get(section)
                    if isinstance(curr, dict) and isinstance(values, dict):
                        base_data[section] = _deep_merge(curr, values)
                    else:
                        base_data[section] = copy.deepcopy(values)
                    self._data = base_data
                    self._write_to_disk_unlocked(self._data)
                    return copy.deepcopy(self._data[section])

            curr = self._data.get(section)
            if isinstance(curr, dict) and isinstance(values, dict):
                self._data[section] = _deep_merge(curr, values)
            else:
                self._data[section] = copy.deepcopy(values)
            return copy.deepcopy(self._data[section])

    def set_value(self, section: str, key: str | None, value: Any, persist: bool = True) -> None:
        """Set a top-level value (key=None) or nested key within a section."""
        with self._lock:
            if persist:
                with cross_process_file_lock(self._lock_file_path()):
                    base_data = (
                        self._read_from_disk_unlocked()
                        if os.path.exists(self.path)
                        else copy.deepcopy(self._data)
                    )
                    if key is None:
                        base_data[section] = copy.deepcopy(value)
                    else:
                        if not isinstance(base_data.get(section), dict):
                            base_data[section] = {}
                        base_data[section][key] = copy.deepcopy(value)
                    self._data = base_data
                    self._write_to_disk_unlocked(self._data)
                return

            if key is None:
                self._data[section] = copy.deepcopy(value)
            else:
                if not isinstance(self._data.get(section), dict):
                    self._data[section] = {}
                self._data[section][key] = copy.deepcopy(value)

    def resolve_output_dir(self, project_title: str) -> str:
        """Resolve and ensure writable output directory for a project."""
        output_cfg = self.get_section("output")
        raw_base = str(output_cfg.get("base_dir") or "").strip()
        if raw_base:
            base_dir = os.path.expanduser(raw_base)
        else:
            base_dir = os.path.join(os.path.expanduser("~"), "Desktop")

        raw_prefix = str(output_cfg.get("folder_prefix") or "").strip()
        clean_title = sanitize_filename(project_title, "UnknownProject")
        if raw_prefix:
            clean_prefix = sanitize_filename(raw_prefix, "活动文件夹")
            target_dir = os.path.join(base_dir, clean_prefix, clean_title)
        else:
            target_dir = os.path.join(base_dir, clean_title)

        os.makedirs(target_dir, exist_ok=True)
        return target_dir


app_settings = AppSettingsManager()
