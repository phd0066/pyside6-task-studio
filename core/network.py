# -*- coding: utf-8 -*-
import copy
import ipaddress
import json
import os
import random
import socket as _stdlib_socket
import string
import threading
import time
from typing import Any
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import requests as _std_requests
import socks

from core.app_settings import app_settings
from utils.generator import generate_random_ipv4

try:
    from curl_cffi import requests as _cffi_requests
except Exception:
    _cffi_requests = None

# 仅在模块首次导入时捕获未被 socks 劫持的原生 socket
if _stdlib_socket.socket is not socks.socksocket:
    _ORIG_SOCKET = _stdlib_socket.socket
else:
    _ORIG_SOCKET = getattr(socks, "_orig_socket", _stdlib_socket.socket)

_SUPPORTED_SCHEMES = ("http://", "https://", "socks5://", "socks5h://", "socks4://")


def is_proxy_url(value: Any) -> bool:
    """Return True if value looks like an explicit proxy URL."""
    if not value:
        return False
    return str(value).strip().lower().startswith(_SUPPORTED_SCHEMES)


def normalize_proxy_url(raw: str, default_scheme: str = "http") -> str:
    """Normalize common proxy formats into scheme://[user:pass@]host:port."""
    text = str(raw or "").strip()
    if not text:
        return ""

    scheme = str(default_scheme or "http").strip().lower().rstrip(":/")
    if scheme not in ("http", "https", "socks5", "socks5h", "socks4"):
        scheme = "http"

    lower = text.lower()
    for prefix in _SUPPORTED_SCHEMES:
        if lower.startswith(prefix):
            return prefix + text[len(prefix):]

    if "@" in text:
        lhs, rhs = text.rsplit("@", 1)
        if ":" in rhs and rhs.rsplit(":", 1)[1].isdigit():
            if ":" in lhs:
                u, p = lhs.split(":", 1)
                return f"{scheme}://{quote(unquote(u), safe='')}:{quote(unquote(p), safe='')}@{rhs}"
            return f"{scheme}://{quote(unquote(lhs), safe='')}@{rhs}"

    if not text.startswith("["):
        parts = text.split(":", 3)
        if len(parts) == 4 and parts[1].isdigit() and parts[0] and parts[2]:
            host, port, user, pwd = parts
            return (
                f"{scheme}://{quote(user, safe='')}:{quote(pwd, safe='')}@{host}:{port}"
            )
        if len(parts) == 2 and parts[1].isdigit() and parts[0]:
            return f"{scheme}://{text}"

    if ":" in text:
        return f"{scheme}://{text}"

    return ""


def mask_proxy_url(url: str) -> str:
    """Hide proxy credentials before printing to UI logs."""
    text = str(url or "").strip()
    if not text:
        return ""
    try:
        parsed = urlsplit(text)
        if parsed.password is not None:
            user = parsed.username or ""
            host = parsed.hostname or ""
            if ":" in host and not host.startswith("["):
                host = f"[{host}]"
            port_part = f":{parsed.port}" if parsed.port else ""
            netloc = f"{user}:***@{host}{port_part}"
            return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))
    except Exception:
        pass
    return text


def _extract_proxy_from_json(payload: Any, default_scheme: str = "http") -> str:
    """Recursively extract a proxy endpoint from common proxy API JSON structures."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        for line in payload.splitlines():
            norm = normalize_proxy_url(line, default_scheme=default_scheme)
            if norm:
                return norm
        return ""
    if isinstance(payload, list):
        for item in payload:
            found = _extract_proxy_from_json(item, default_scheme=default_scheme)
            if found:
                return found
        return ""
    if isinstance(payload, dict):
        if "proxy" in payload and payload["proxy"]:
            found = _extract_proxy_from_json(payload["proxy"], default_scheme=default_scheme)
            if found:
                return found

        host = str(payload.get("ip") or payload.get("host") or "").strip()
        port = str(payload.get("port") or "").strip()
        if host and port.isdigit():
            scheme = str(payload.get("scheme") or payload.get("protocol") or default_scheme).strip().lower()
            user = str(payload.get("user") or payload.get("username") or "").strip()
            pwd = str(payload.get("pass") or payload.get("password") or "").strip()
            if user:
                auth = f"{quote(user, safe='')}:{quote(pwd, safe='')}@" if pwd else f"{quote(user, safe='')}@"
                return normalize_proxy_url(f"{scheme}://{auth}{host}:{port}", default_scheme=default_scheme)
            return normalize_proxy_url(f"{scheme}://{host}:{port}", default_scheme=default_scheme)

        for key in ("data", "proxies", "list", "result", "items"):
            if key in payload and payload[key] is not None:
                found = _extract_proxy_from_json(payload[key], default_scheme=default_scheme)
                if found:
                    return found
    return ""


def _parse_ip_text(text: str) -> str:
    """Parse and validate an IPv4/IPv6 address from raw response text."""
    candidate = str(text or "").strip()
    if not candidate:
        return ""
    if "," in candidate:
        candidate = candidate.split(",", 1)[0].strip()
    try:
        ipaddress.ip_address(candidate)
        return candidate
    except ValueError:
        return ""


def _decode_resp_text(resp) -> str:
    """Decode HTTP response body as UTF-8 cleanly to avoid short-body charset misdetection."""
    raw = getattr(resp, "content", None)
    if isinstance(raw, (bytes, bytearray)):
        return raw.decode("utf-8", errors="ignore").strip()
    return str(getattr(resp, "text", "") or "").strip()


def probe_exit_ip(
    session,
    ip_check_urls: list[str] | None = None,
    timeout: float = 5.0,
) -> str:
    """Probe the active session's public exit IP across configured endpoints."""
    urls = ip_check_urls or app_settings.get("proxy", "ip_check_urls") or [
        "https://api.ipify.org?format=json",
        "https://ifconfig.me/ip",
    ]
    for url in urls:
        check_url = str(url or "").strip()
        if not check_url:
            continue
        try:
            resp = session.get(check_url, timeout=timeout)
            if getattr(resp, "status_code", 0) != 200:
                continue
            body = _decode_resp_text(resp)
            if not body:
                continue
            try:
                data = json.loads(body)
                if isinstance(data, dict):
                    for field in ("ip", "origin", "query", "address"):
                        ip_val = _parse_ip_text(str(data.get(field) or ""))
                        if ip_val:
                            return ip_val
            except Exception:
                pass
            ip_val = _parse_ip_text(body)
            if ip_val:
                return ip_val
        except Exception:
            continue
    return ""


class VPNManager:
    """Manages local/LAN VPN proxy mounting, environment variables, and optional socket patching."""

    _ENV_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")

    def __init__(self):
        self._lock = threading.RLock()
        self._config: dict[str, Any] | None = None

    def get_active_config(self) -> dict[str, Any]:
        with self._lock:
            if self._config is not None:
                return copy.deepcopy(self._config)
        return app_settings.get_section("vpn")

    @staticmethod
    def _parse_port(value: Any) -> int:
        try:
            port = int(str(value or 0).strip())
            return port if 0 <= port <= 65535 else 0
        except (ValueError, TypeError):
            return 0

    def build_proxy_url(self, vpn_cfg: dict[str, Any] | None = None) -> str:
        cfg = vpn_cfg if vpn_cfg is not None else self.get_active_config()
        if not isinstance(cfg, dict):
            return ""
        mode = str(cfg.get("mode") or "direct").strip().lower()
        host = str(cfg.get("host") or "").strip()
        port = self._parse_port(cfg.get("port"))
        if mode != "local_proxy" or not host or port <= 0:
            return ""

        protocol = str(cfg.get("protocol") or "socks5").strip().lower()
        if protocol not in ("socks5", "socks5h", "http", "https"):
            protocol = "socks5"

        user = str(cfg.get("username") or "").strip()
        pwd = str(cfg.get("password") or "").strip()
        if user:
            auth = f"{quote(user, safe='')}:{quote(pwd, safe='')}@" if pwd else f"{quote(user, safe='')}@"
        else:
            auth = ""

        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        return f"{protocol}://{auth}{host}:{port}"

    def get_proxies_dict(self, vpn_cfg: dict[str, Any] | None = None) -> dict[str, str]:
        url = self.build_proxy_url(vpn_cfg)
        if not url:
            return {}
        return {"http": url, "https": url}

    def get_active_port(self, vpn_cfg: dict[str, Any] | None = None) -> int:
        cfg = vpn_cfg if vpn_cfg is not None else self.get_active_config()
        if not isinstance(cfg, dict):
            return 0
        mode = str(cfg.get("mode") or "direct").strip().lower()
        if mode != "local_proxy":
            return 0
        return self._parse_port(cfg.get("port"))

    def apply(self, vpn_cfg: dict[str, Any]) -> tuple[bool, str]:
        with self._lock:
            cfg = copy.deepcopy(vpn_cfg) if isinstance(vpn_cfg, dict) else {"mode": "direct"}

            # 1. 始终先清理环境变量与 socket 钩子，保证每次切换都幂等可逆
            for k in self._ENV_KEYS:
                os.environ.pop(k, None)
            socks.set_default_proxy(None)
            _stdlib_socket.socket = _ORIG_SOCKET

            mode = str(cfg.get("mode") or "direct").strip().lower()
            host = str(cfg.get("host") or "").strip()
            port = self._parse_port(cfg.get("port"))

            if mode == "direct" or port <= 0:
                cfg["mode"] = "direct"
                self._config = cfg
                return True, "已切换为直连 / 系统 TUN 网卡模式（已清除本地代理与 socket 钩子）"

            if not host or not (1 <= port <= 65535):
                return False, f"代理主机或端口无效: {host}:{cfg.get('port')}"

            proxy_url = self.build_proxy_url(cfg)
            for k in self._ENV_KEYS:
                os.environ[k] = proxy_url

            patch_socket = bool(cfg.get("patch_socket", False))
            if patch_socket:
                protocol = str(cfg.get("protocol") or "socks5").strip().lower()
                socks_type = socks.SOCKS5 if protocol in ("socks5", "socks5h") else socks.HTTP
                user = str(cfg.get("username") or "").strip() or None
                pwd = str(cfg.get("password") or "").strip() or None
                rdns = bool(cfg.get("rdns", True))
                socks.set_default_proxy(
                    socks_type, host, port, rdns=rdns, username=user, password=pwd
                )
                _stdlib_socket.socket = socks.socksocket

            self._config = cfg
            suffix = "（含全局 socket 劫持）" if patch_socket else "（仅代理环境变量/按需路由）"
            return True, f"已挂载本地/局域网代理: {mask_proxy_url(proxy_url)} {suffix}"

    def test_connection(
        self,
        vpn_cfg: dict[str, Any],
        timeout: float = 5.0,
        ip_check_urls: list[str] | None = None,
    ) -> tuple[bool, str]:
        cfg = copy.deepcopy(vpn_cfg) if isinstance(vpn_cfg, dict) else {"mode": "direct"}
        mode = str(cfg.get("mode") or "direct").strip().lower()
        host = str(cfg.get("host") or "").strip()
        port = self._parse_port(cfg.get("port"))

        latency_info = ""
        proxies: dict[str, str] = {}

        if mode == "local_proxy":
            if not host or not (1 <= port <= 65535):
                return False, "代理主机或端口无效（端口需在 1~65535 之间）"

            # 使用未被劫持的原生 socket 测试本地/局域网代理端口可达性
            t0 = time.monotonic()
            sock = None
            try:
                sock = _ORIG_SOCKET(_stdlib_socket.AF_INET6 if ":" in host else _stdlib_socket.AF_INET, _stdlib_socket.SOCK_STREAM)
                sock.settimeout(timeout)
                sock.connect((host, port))
                latency_ms = int((time.monotonic() - t0) * 1000)
                latency_info = f"TCP 握手 {latency_ms}ms"
            except Exception as e:
                return False, f"无法连接代理端口 {host}:{port} -> {e}"
            finally:
                if sock is not None:
                    try:
                        sock.close()
                    except Exception:
                        pass

            proxies = self.get_proxies_dict(cfg)

        sess = None
        try:
            if _cffi_requests is not None:
                sess = _cffi_requests.Session(trust_env=False)
            else:
                sess = _std_requests.Session()
                sess.trust_env = False
            sess.proxies = proxies
            exit_ip = probe_exit_ip(sess, ip_check_urls=ip_check_urls, timeout=timeout)
            if exit_ip:
                if mode == "local_proxy":
                    return True, f"连接成功 ({latency_info}) | 出口 IP: {exit_ip}"
                return True, f"直连/TUN 出口探测成功 | 当前公网 IP: {exit_ip}"

            if mode == "local_proxy":
                return False, f"{latency_info} 成功，但未能在超时内探测到出口 IP（请检查协议类型或节点连通性）"
            return False, "直连/TUN 出口 IP 探测失败，请检查网络连接"
        except Exception as e:
            return False, f"出口探测异常: {e}"
        finally:
            if sess is not None:
                try:
                    sess.close()
                except Exception:
                    pass


vpn_manager = VPNManager()


def fetch_proxy_from_api(
    api_url: str,
    scheme: str = "http",
    use_vpn: bool = False,
    timeout: float = 10.0,
    max_retries: int = 3,
    log_cb=None,
) -> str:
    """Fetch a proxy node from an HTTP API endpoint and normalize its URL."""
    url = str(api_url or "").strip()
    if not url or not url.lower().startswith(("http://", "https://")):
        if log_cb:
            log_cb("⚠️ 动态代理 API 地址无效，请在「动态代理 / IP 池配置」中设置")
        return ""

    proxies = vpn_manager.get_proxies_dict() if use_vpn else {}
    last_err = ""

    for attempt in range(1, max_retries + 1):
        sess = None
        try:
            sess = _std_requests.Session()
            sess.trust_env = False
            resp = sess.get(url, proxies=proxies, timeout=timeout)
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code}"
            else:
                body = _decode_resp_text(resp)
                if not body:
                    last_err = "API 返回空内容"
                else:
                    # 1. 尝试 JSON 格式解析
                    try:
                        data = json.loads(body)
                        found = _extract_proxy_from_json(data, default_scheme=scheme)
                        if found:
                            return found
                        last_err = f"JSON 中未找到可用代理字段: {body[:100]}"
                    except ValueError:
                        # 2. 纯文本行格式解析
                        for line in body.splitlines():
                            stripped = line.strip()
                            if not stripped or stripped.startswith(("#", "//", "{", "[")):
                                continue
                            norm = normalize_proxy_url(stripped, default_scheme=scheme)
                            if norm:
                                return norm
                        last_err = f"文本响应格式不可识别: {body[:100]}"
        except Exception as e:
            last_err = str(e)[:80]
        finally:
            if sess is not None:
                try:
                    sess.close()
                except Exception:
                    pass

        if attempt < max_retries:
            time.sleep(1.0)

    if log_cb:
        log_cb(f"❌ API 提取代理失败 ({last_err})")
    return ""


class ProxyPool:
    """Thread-safe local text proxy pool with automatic mtime reload."""

    def __init__(self):
        self._lock = threading.RLock()
        self._cache: dict[str, dict[str, Any]] = {}

    def _load_locked(self, file_path: str, default_scheme: str = "http") -> list[str]:
        norm_path = os.path.abspath(os.path.expanduser(str(file_path or "").strip()))
        if not norm_path or not os.path.isfile(norm_path):
            return []

        mtime = os.path.getmtime(norm_path)
        entry = self._cache.get(norm_path)
        if entry and entry["mtime"] == mtime:
            return entry["proxies"]

        proxies: list[str] = []
        with open(norm_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                stripped = line.strip()
                if not stripped or stripped.startswith(("#", "//")):
                    continue
                norm = normalize_proxy_url(stripped, default_scheme=default_scheme)
                if norm:
                    proxies.append(norm)

        self._cache[norm_path] = {
            "mtime": mtime,
            "proxies": proxies,
            "index": 0,
        }
        return proxies

    def count(self, file_path: str, default_scheme: str = "http") -> int:
        if not str(file_path or "").strip():
            return 0
        with self._lock:
            return len(self._load_locked(file_path, default_scheme=default_scheme))

    def next_proxy(
        self,
        file_path: str,
        strategy: str = "round_robin",
        default_scheme: str = "http",
    ) -> tuple[str, int]:
        raw_path = str(file_path or "").strip()
        if not raw_path:
            return "", 0
        norm_path = os.path.abspath(os.path.expanduser(raw_path))
        with self._lock:
            proxies = self._load_locked(norm_path, default_scheme=default_scheme)
            total = len(proxies)
            if total == 0:
                return "", 0

            if str(strategy or "round_robin").strip().lower() == "random":
                return random.choice(proxies), total

            entry = self._cache[norm_path]
            idx = entry["index"] % total
            entry["index"] = (idx + 1) % total
            return proxies[idx], total


class _SafeFormatDict(dict):
    def __missing__(self, key):
        return ""


def build_tunnel_proxy(tunnel_cfg: dict[str, Any], wallet_seed: str = "") -> tuple[str, str]:
    """Build a parameterized dynamic residential tunnel proxy URL."""
    if not isinstance(tunnel_cfg, dict):
        return "", ""

    gateway = str(tunnel_cfg.get("gateway") or "").strip()
    try:
        port = int(tunnel_cfg.get("port") or 0)
    except (ValueError, TypeError):
        port = 0

    if not gateway or port <= 0:
        return "", ""

    scheme = str(tunnel_cfg.get("scheme") or "http").strip().lower()
    if scheme not in ("http", "https", "socks5", "socks5h"):
        scheme = "http"

    raw_countries = tunnel_cfg.get("countries") or []
    if isinstance(raw_countries, str):
        countries = [c.strip().upper() for c in raw_countries.split(",") if c.strip()]
    else:
        countries = [str(c).strip().upper() for c in raw_countries if str(c).strip()]

    country = random.choice(countries) if countries else ""
    session_id = "".join(random.choices(string.ascii_letters + string.digits, k=10))
    channel = str(tunnel_cfg.get("channel") or "").strip()
    password = str(tunnel_cfg.get("password") or "").strip()
    proxy_type = str(tunnel_cfg.get("proxy_type") or "").strip()
    sticky = str(tunnel_cfg.get("sticky_minutes") or "10").strip()
    template = str(
        tunnel_cfg.get("username_template")
        or "{channel}-{proxy_type}-country_{country}-r_{sticky}m-s_{session}"
    )

    if channel or "{channel}" not in template or not template.startswith("{channel}"):
        try:
            user = template.format_map(
                _SafeFormatDict(
                    channel=channel,
                    proxy_type=proxy_type,
                    country=country,
                    sticky=sticky,
                    session=session_id,
                    seed=str(wallet_seed or ""),
                )
            ).strip("-_")
        except Exception:
            user = channel
    else:
        user = ""

    if ":" in gateway and not gateway.startswith("["):
        gateway = f"[{gateway}]"

    if user:
        auth = f"{quote(user, safe='')}:{quote(password, safe='')}@" if password else f"{quote(user, safe='')}@"
    else:
        auth = ""

    return f"{scheme}://{auth}{gateway}:{port}", country


class ProxyManager:
    """Unified session proxy rotation across direct/VPN, virtual header IP, and dynamic providers."""

    def __init__(self):
        self.pool = ProxyPool()

    def acquire_dynamic_proxy(
        self,
        proxy_cfg: dict[str, Any],
        ui_proxy_text: str = "",
        wallet_seed: str = "",
        log_cb=None,
    ) -> tuple[str, str, str]:
        """Acquire a dynamic proxy URL. Returns (proxy_url, provider_used, tag)."""
        provider = str(proxy_cfg.get("dynamic_provider") or "tunnel").strip().lower()
        ui_text = str(ui_proxy_text or "").strip()

        if provider == "api":
            url = ui_text or str(proxy_cfg.get("api_url") or "").strip()
            scheme = str(proxy_cfg.get("api_scheme") or "http").strip().lower()
            use_vpn = bool(proxy_cfg.get("api_use_vpn", False))
            proxy_url = fetch_proxy_from_api(
                url, scheme=scheme, use_vpn=use_vpn, log_cb=log_cb
            )
            return proxy_url, "api", ""

        if provider == "pool":
            pool_file = (
                ui_text
                if (ui_text and os.path.isfile(os.path.expanduser(ui_text)))
                else str(proxy_cfg.get("pool_file") or "").strip()
            )
            strategy = str(proxy_cfg.get("pool_strategy") or "round_robin").strip().lower()
            proxy_url, total = self.pool.next_proxy(pool_file, strategy=strategy)
            tag = f"池:{total}" if total > 0 else ""
            if not proxy_url and log_cb:
                log_cb("⚠️ 本地代理池为空或文件不存在，请检查「动态代理 / IP 池配置」")
            return proxy_url, "pool", tag

        if provider == "direct_proxy":
            raw = ui_text or str(proxy_cfg.get("direct_proxy") or "").strip()
            proxy_url = normalize_proxy_url(raw)
            if not proxy_url and log_cb:
                log_cb("⚠️ 固定代理地址格式无效或未填写，请检查「动态代理 / IP 池配置」")
            return proxy_url, "direct_proxy", ""

        # 默认 tunnel 模式
        tunnel_cfg = proxy_cfg.get("tunnel") if isinstance(proxy_cfg.get("tunnel"), dict) else {}
        if not str(tunnel_cfg.get("gateway") or "").strip() and ui_text:
            lower = ui_text.lower()
            if lower.startswith(("http://", "https://")) and "@" not in ui_text:
                rest = ui_text.split("://", 1)[1]
                if "/" in rest or "?" in rest:
                    if log_cb:
                        log_cb(
                            "⚠️ 检测到输入框像是提取 API 链接，但当前为隧道模式；请在「动态代理 / IP 池配置」中切换为 API 模式"
                        )
                    return "", "tunnel", ""
            return normalize_proxy_url(ui_text), "direct_proxy", ""

        proxy_url, country = build_tunnel_proxy(tunnel_cfg, wallet_seed=wallet_seed)
        return proxy_url, "tunnel", country

    def rotate_session_proxy(
        self,
        worker_config,
        session,
        wallet_seed: str = "",
        log_cb=None,
        probe_ip: bool = False,
        fallback_random_ip: bool = False,
        reason: str = "",
    ) -> str:
        """Apply or rotate proxy on a session according to worker_config.proxy_type."""
        ptype = getattr(worker_config, "proxy_type", 0)
        proxy_cfg = getattr(worker_config, "proxy_settings", None)
        if not isinstance(proxy_cfg, dict):
            proxy_cfg = app_settings.get_section("proxy")

        vpn_cfg = getattr(worker_config, "vpn_config", None)
        if not isinstance(vpn_cfg, dict):
            vpn_cfg = vpn_manager.get_active_config()

        vpn_proxies = vpn_manager.get_proxies_dict(vpn_cfg)
        ip_check_urls = proxy_cfg.get("ip_check_urls")
        should_probe = bool(probe_ip and proxy_cfg.get("probe_exit_ip", True))

        if ptype == 0:
            worker_config.proxy = ""
            session.proxies = vpn_proxies
            if should_probe:
                real_ip = probe_exit_ip(session, ip_check_urls=ip_check_urls)
                if real_ip:
                    if log_cb:
                        log_cb(f"🌐 当前直连/VPN 出口 IP: {real_ip}")
                    return real_ip
            return generate_random_ipv4() if fallback_random_ip else ""

        if ptype == 1:
            fake_ip = generate_random_ipv4()
            worker_config.proxy = fake_ip
            session.proxies = vpn_proxies
            return fake_ip

        if ptype in (2, 3):
            ui_proxy_text = str(getattr(worker_config, "api_proxy_url", "") or "").strip()
            new_proxy, provider_used, tag = self.acquire_dynamic_proxy(
                proxy_cfg=proxy_cfg,
                ui_proxy_text=ui_proxy_text,
                wallet_seed=wallet_seed,
                log_cb=log_cb,
            )

            if new_proxy:
                worker_config.proxy = new_proxy
                session.proxies = {"http": new_proxy, "https": new_proxy}

                tag_part = f" [{tag}]" if tag else ""
                reason_part = f" [{reason}]" if reason else ""
                if log_cb:
                    log_cb(f"🔄 装配动态代理 ({provider_used}): {mask_proxy_url(new_proxy)}{tag_part}{reason_part}")

                if probe_ip:
                    if should_probe:
                        real_ip = probe_exit_ip(session, ip_check_urls=ip_check_urls)
                        if real_ip:
                            if log_cb:
                                log_cb(f"🌐 当前代理真实出口 IP 探测成功: {real_ip}")
                            return real_ip
                    return generate_random_ipv4() if fallback_random_ip else ""

                return new_proxy

            if log_cb:
                log_cb("⚠️ 未能获取到可用动态代理，已回退到直连/VPN，请检查「动态代理 / IP 池配置」")
            worker_config.proxy = ""
            session.proxies = vpn_proxies
            return generate_random_ipv4() if fallback_random_ip else ""

        return getattr(worker_config, "proxy", "")


proxy_manager = ProxyManager()


def rotate_session_proxy(
    worker_config,
    session,
    wallet_seed: str = "",
    log_cb=None,
    probe_ip: bool = False,
    fallback_random_ip: bool = False,
    reason: str = "",
) -> str:
    return proxy_manager.rotate_session_proxy(
        worker_config=worker_config,
        session=session,
        wallet_seed=wallet_seed,
        log_cb=log_cb,
        probe_ip=probe_ip,
        fallback_random_ip=fallback_random_ip,
        reason=reason,
    )


def build_web3_request_kwargs(
    worker_config=None,
    timeout: int = 20,
    prefer_dynamic: bool = False,
) -> dict[str, Any]:
    """Build Web3 HTTPProvider request_kwargs using dynamic proxy or active VPN config."""
    if prefer_dynamic and worker_config is not None:
        curr_proxy = getattr(worker_config, "proxy", "")
        if is_proxy_url(curr_proxy):
            return {"proxies": {"http": curr_proxy, "https": curr_proxy}, "timeout": timeout}

    vpn_cfg = getattr(worker_config, "vpn_config", None) if worker_config is not None else None
    if isinstance(vpn_cfg, dict):
        proxies = vpn_manager.get_proxies_dict(vpn_cfg)
        return {"proxies": proxies, "timeout": timeout} if proxies else {"timeout": timeout}

    active_cfg = vpn_manager.get_active_config()
    if isinstance(active_cfg, dict) and active_cfg:
        proxies = vpn_manager.get_proxies_dict(active_cfg)
        return {"proxies": proxies, "timeout": timeout} if proxies else {"timeout": timeout}

    if worker_config is not None:
        try:
            port = int(str(getattr(worker_config, "vpn_port", 0) or 0).strip())
        except (ValueError, TypeError):
            port = 0
        if 1 <= port <= 65535:
            url = f"http://127.0.0.1:{port}"
            return {"proxies": {"http": url, "https": url}, "timeout": timeout}

    return {"timeout": timeout}


def get_tunnel_ttl_seconds(worker_config=None) -> int:
    """Return configured tunnel proxy TTL seconds (minimum 30s, default 510s)."""
    proxy_cfg = getattr(worker_config, "proxy_settings", None) if worker_config is not None else None
    if not isinstance(proxy_cfg, dict):
        proxy_cfg = app_settings.get_section("proxy")
    tunnel_cfg = proxy_cfg.get("tunnel") if isinstance(proxy_cfg.get("tunnel"), dict) else {}
    try:
        ttl = int(tunnel_cfg.get("ttl_seconds") or 510)
        return max(30, ttl)
    except (ValueError, TypeError):
        return 510
