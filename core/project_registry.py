# -*- coding: utf-8 -*-
import ast
import copy
import importlib
import importlib.util
import os
import sys
import threading
import warnings
from dataclasses import dataclass, field
from typing import Any

from core.app_settings import app_settings
from utils.tools import get_app_root_dir, get_resource_path

_SYMBOL_LOCK = threading.RLock()
_SYMBOL_CACHE: dict[str, Any] = {}


class DefaultProjectConfig:
    """Fallback batch configuration when a plugin has no config.py."""

    def __init__(self):
        self.yanghao_total_accounts = 0
        self.thread_count = 5
        self.total_accounts = 100
        self.code_retry = 3
        self.gmail = []
        self.password = ""
        self.password_type = False
        self.current_count = 0
        self.proxy = ""
        self.referCode = ""
        self.proxy_type = 0
        self.vpn_port = "0"
        self.captcha_api_key = ""
        self.api_proxy_url = ""
        self.extras: dict[str, Any] = {}


class DefaultYangHaoConfig:
    """Fallback task configuration when a plugin has no yanghao_config.py."""

    def __init__(self):
        self.vpn_port = "0"
        self.worker_type = 0
        self.proxy = ""
        self.useragent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
        )
        self.referralCode = ""
        self.secret_token = ""
        self.zhuanzhang_value = ""
        self.api_proxy_url = ""
        self.proxy_type = 0
        self.api_key = ""
        self.extras: dict[str, Any] = {}


BUILTIN_TASK_REGISTRIES: dict[str, dict[int, str]] = {
    "DemoEval": {
        0: "projects.DemoEval.eval_batch_task.EvalBatchTask",
        1: "projects.DemoEval.loop_monitor_task.LoopMonitorTask",
    },
}

BUILTIN_LOOP_PROJECTS: set[str] = set()

DEFAULT_SAVE_RULES: dict[str, list[dict[str, Any]]] = {
    "eval_batch_done": [
        {"file": "eval_results", "fields": ["info_1", "info_2", "info_3"]},
    ],
    "loop_check_done": [
        {"file": "monitor_results", "fields": ["info_1", "data"]},
    ],
}

BUILTIN_PROJECT_UI_SPECS: dict[str, dict[str, Any]] = {
    "DemoEval": {
        "use_unified_ui": True,
        "execution_mode": "batch",
        "task_modes": {
            0: "HTTP/API 批量接口评测",
            1: "定时状态巡检（循环模式）",
        },
        "task_execution_modes": {
            0: "batch",
            1: "loop",
        },
        "show_invite_code": False,
        "show_batch_fields": True,
    },
}


@dataclass
class ProjectSpec:
    name: str
    ui_rel_path: str
    config_cls_path: str | None = None
    yanghao_config_cls_path: str | None = None
    batch_task_cls_path: str | None = None
    task_registry: dict[int, str] = field(default_factory=dict)
    save_rules: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    execution_mode: str = "batch"
    task_modes: dict[int, str] = field(default_factory=dict)
    task_execution_modes: dict[int, str] = field(default_factory=dict)
    extra_fields: list[dict[str, Any]] = field(default_factory=list)
    show_invite_code: bool = False
    show_batch_fields: bool = True
    use_unified_ui: bool = True


def load_symbol(dotted_path: str) -> Any:
    """Thread-safe dynamic class/symbol loader with module path caching."""
    if not dotted_path or "." not in dotted_path:
        raise ValueError(f"无效的模块路径: {dotted_path}")

    with _SYMBOL_LOCK:
        if dotted_path in _SYMBOL_CACHE:
            return _SYMBOL_CACHE[dotted_path]

        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and meipass not in sys.path:
            sys.path.insert(0, meipass)

        root_dir = get_app_root_dir()
        if root_dir not in sys.path:
            sys.path.insert(0, root_dir)

        module_path, attr_name = dotted_path.rsplit(".", 1)
        module = importlib.import_module(module_path)
        symbol = getattr(module, attr_name)
        _SYMBOL_CACHE[dotted_path] = symbol
        return symbol


def _module_exists_on_disk(projects_root: str, dotted_path: str) -> bool:
    """Check whether a projects.<Name>.<mod>.<Cls> file exists under projects_root."""
    parts = dotted_path.split(".")
    if len(parts) < 4 or parts[0] != "projects":
        return True
    mod_file = os.path.join(projects_root, *parts[1:-1]) + ".py"
    return os.path.isfile(mod_file)


def _scan_run_one_classes(project_dir: str, project_name: str) -> dict[int, str]:
    """Automatically discover classes implementing run_one() inside a plugin folder."""
    candidates: list[tuple[int, str]] = []
    if not os.path.isdir(project_dir):
        return {}

    for fn in sorted(os.listdir(project_dir)):
        if not fn.endswith(".py") or fn.startswith("_") or fn[0].isdigit():
            continue
        if fn in ("config.py", "yanghao_config.py", "task.py"):
            continue
        file_path = os.path.join(project_dir, fn)
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                source = f.read()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(source, filename=file_path)
        except Exception:
            continue

        mod_name = fn[:-3]
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                has_run_one = any(
                    isinstance(b, ast.FunctionDef) and b.name == "run_one"
                    for b in node.body
                )
                if has_run_one:
                    candidates.append((1, f"projects.{project_name}.{mod_name}.{node.name}"))
                    break

    candidates.sort(key=lambda x: (x[0], x[1]))
    return {idx: path for idx, (_, path) in enumerate(candidates)}


def _load_project_meta(project_dir: str, project_name: str) -> dict[str, Any]:
    """Load optional per-plugin UI/mode metadata from builtins and project_meta.py."""
    meta: dict[str, Any] = copy.deepcopy(BUILTIN_PROJECT_UI_SPECS.get(project_name, {}))
    meta_file = os.path.join(project_dir, "project_meta.py")
    has_meta_mod = os.path.isfile(meta_file)
    if not has_meta_mod and not os.path.isdir(project_dir):
        try:
            has_meta_mod = importlib.util.find_spec(f"projects.{project_name}.project_meta") is not None
        except Exception:
            has_meta_mod = False

    if has_meta_mod:
        try:
            mod_meta = load_symbol(f"projects.{project_name}.project_meta.PROJECT_META")
            if isinstance(mod_meta, dict):
                for k, v in mod_meta.items():
                    meta[k] = copy.deepcopy(v)
        except Exception:
            pass
    return meta


def _resolve_ui_rel_path(
    project_name: str,
    override_ui: str | None = None,
    use_unified_ui: bool = True,
) -> tuple[str, bool]:
    """Resolve the .ui file path relative to app root and whether it uses unified main.ui."""
    if override_ui:
        rel = override_ui if override_ui.startswith("gui/") else f"gui/{override_ui}"
        if os.path.isfile(get_resource_path(rel)):
            return rel, (rel == "gui/main.ui")

    if use_unified_ui and os.path.isfile(get_resource_path("gui/main.ui")):
        return "gui/main.ui", True

    proj_ui = f"gui/{project_name}.ui"
    if os.path.isfile(get_resource_path(proj_ui)):
        return proj_ui, False

    return "gui/main.ui", True


def discover_projects() -> dict[str, ProjectSpec]:
    """Discover all plugins from disk and merge builtin + user override registries."""
    projects_root = get_resource_path("projects")
    user_overrides = app_settings.get_section("projects")
    specs: dict[str, ProjectSpec] = {}

    dir_names: list[str] = []
    if os.path.isdir(projects_root):
        for entry in sorted(os.listdir(projects_root)):
            if entry.startswith((".", "_")):
                continue
            if os.path.isdir(os.path.join(projects_root, entry)):
                dir_names.append(entry)

    for builtin_name in BUILTIN_TASK_REGISTRIES:
        if builtin_name not in dir_names:
            try:
                if importlib.util.find_spec(f"projects.{builtin_name}") is not None:
                    dir_names.append(builtin_name)
            except Exception:
                pass

    for name in sorted(set(dir_names), key=str.lower):
        proj_dir = os.path.join(projects_root, name)
        override = user_overrides.get(name) if isinstance(user_overrides.get(name), dict) else {}
        meta = _load_project_meta(proj_dir, name)

        has_dir = os.path.isdir(proj_dir)
        cfg_path = (
            f"projects.{name}.config.ProjectConfig"
            if (not has_dir or os.path.isfile(os.path.join(proj_dir, "config.py")))
            else None
        )
        yh_cfg_path = (
            f"projects.{name}.yanghao_config.ProjectYangHaoConfig"
            if (not has_dir or os.path.isfile(os.path.join(proj_dir, "yanghao_config.py")))
            else None
        )
        batch_task_path = (
            f"projects.{name}.task.ProjectTask"
            if (not has_dir or os.path.isfile(os.path.join(proj_dir, "task.py")))
            else None
        )

        if name in BUILTIN_TASK_REGISTRIES:
            raw_registry = BUILTIN_TASK_REGISTRIES[name]
            if has_dir:
                task_registry = {
                    idx: path
                    for idx, path in raw_registry.items()
                    if _module_exists_on_disk(projects_root, path)
                }
            else:
                task_registry = dict(raw_registry)
        else:
            task_registry = _scan_run_one_classes(proj_dir, name) if has_dir else {}

        for reg_src in (meta.get("task_registry"), override.get("task_registry")):
            if isinstance(reg_src, dict):
                for k, v in reg_src.items():
                    try:
                        task_registry[int(k)] = str(v)
                    except (ValueError, TypeError):
                        continue

        want_unified = bool(meta.get("use_unified_ui", True))
        override_ui = override.get("ui_file") or meta.get("ui_file")
        ui_rel, is_unified = _resolve_ui_rel_path(name, override_ui, use_unified_ui=want_unified)

        proj_save_rules: dict[str, list[dict[str, Any]]] = {}
        for sr_src in (meta.get("save_rules"), override.get("save_rules")):
            if isinstance(sr_src, dict):
                for step, rules in sr_src.items():
                    if isinstance(rules, list):
                        proj_save_rules[step] = copy.deepcopy(rules)

        raw_mode = str(override.get("execution_mode") or meta.get("execution_mode") or "").strip().lower()
        if raw_mode in ("loop", "batch"):
            exec_mode = raw_mode
        else:
            exec_mode = "loop" if name in BUILTIN_LOOP_PROJECTS else "batch"

        task_execution_modes: dict[int, str] = {}
        for em_src in (meta.get("task_execution_modes"), override.get("task_execution_modes")):
            if isinstance(em_src, dict):
                for k, v in em_src.items():
                    mode_val = str(v).strip().lower()
                    if mode_val not in ("loop", "batch"):
                        continue
                    try:
                        task_execution_modes[int(k)] = mode_val
                    except (ValueError, TypeError):
                        continue

        raw_modes = meta.get("task_modes")
        task_modes: dict[int, str] = {}
        if isinstance(raw_modes, dict):
            for k, v in raw_modes.items():
                try:
                    task_modes[int(k)] = str(v)
                except (ValueError, TypeError):
                    continue
        elif isinstance(raw_modes, (list, tuple)):
            for idx, v in enumerate(raw_modes):
                task_modes[idx] = str(v)

        if is_unified and not task_modes and task_registry:
            for idx in sorted(task_registry.keys()):
                task_modes[idx] = f"模式 {idx + 1}" if len(task_registry) > 1 else "一键执行"

        extra_fields = (
            copy.deepcopy(meta.get("extra_fields"))
            if isinstance(meta.get("extra_fields"), list)
            else []
        )

        specs[name] = ProjectSpec(
            name=name,
            ui_rel_path=ui_rel,
            config_cls_path=cfg_path,
            yanghao_config_cls_path=yh_cfg_path,
            batch_task_cls_path=batch_task_path,
            task_registry=task_registry,
            save_rules=proj_save_rules,
            execution_mode=exec_mode,
            task_modes=task_modes,
            task_execution_modes=task_execution_modes,
            extra_fields=extra_fields,
            show_invite_code=bool(meta.get("show_invite_code", False)),
            show_batch_fields=bool(meta.get("show_batch_fields", True)),
            use_unified_ui=is_unified,
        )

    return specs


def resolve_project(name: str | None = None) -> ProjectSpec:
    """Resolve a ProjectSpec by name, falling back cleanly if missing."""
    specs = discover_projects()
    if not specs:
        ui_rel, is_unified = _resolve_ui_rel_path("DemoEval")
        return ProjectSpec(
            name="DemoEval",
            ui_rel_path=ui_rel,
            task_registry=dict(BUILTIN_TASK_REGISTRIES["DemoEval"]),
            use_unified_ui=is_unified,
        )

    target = str(name or "").strip()
    if target and target in specs:
        return specs[target]

    lower_map = {k.lower(): k for k in specs}
    if target and target.lower() in lower_map:
        return specs[lower_map[target.lower()]]

    if "DemoEval" in specs:
        return specs["DemoEval"]

    first_key = next(iter(specs))
    return specs[first_key]


def instantiate_project_config(spec: ProjectSpec) -> Any:
    """Instantiate the plugin's batch config, or fallback DefaultProjectConfig."""
    cfg = None
    if spec.config_cls_path:
        try:
            cls = load_symbol(spec.config_cls_path)
            cfg = cls()
        except Exception:
            cfg = None
    if cfg is None:
        cfg = DefaultProjectConfig()
    if not hasattr(cfg, "extras"):
        cfg.extras = {}
    return cfg


def instantiate_yanghao_config(spec: ProjectSpec) -> Any:
    """Instantiate the plugin's task config, or fallback DefaultYangHaoConfig."""
    cfg = None
    if spec.yanghao_config_cls_path:
        try:
            cls = load_symbol(spec.yanghao_config_cls_path)
            cfg = cls()
        except Exception:
            cfg = None
    if cfg is None:
        cfg = DefaultYangHaoConfig()
    if not hasattr(cfg, "extras"):
        cfg.extras = {}
    return cfg


def load_batch_task_class(spec: ProjectSpec) -> Any | None:
    """Load the plugin's batch task class if defined, else shared DefaultBatchTask."""
    if spec.batch_task_cls_path:
        try:
            return load_symbol(spec.batch_task_cls_path)
        except Exception:
            pass
    try:
        return load_symbol("core.default_batch_task.DefaultBatchTask")
    except Exception:
        return None


def get_merged_save_rules(spec: ProjectSpec | None = None) -> dict[str, list[dict[str, Any]]]:
    """Merge default save rules, plugin save rules, and user global save_rules."""
    merged = copy.deepcopy(DEFAULT_SAVE_RULES)
    if spec and isinstance(spec.save_rules, dict):
        for step, rules in spec.save_rules.items():
            if isinstance(rules, list):
                merged[step] = copy.deepcopy(rules)

    custom = app_settings.get_section("save_rules")
    if isinstance(custom, dict):
        for step, rules in custom.items():
            if isinstance(rules, list):
                merged[step] = copy.deepcopy(rules)
    return merged
