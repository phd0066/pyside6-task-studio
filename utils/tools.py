# -*- coding: utf-8 -*-
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile

try:
    import fcntl
except ImportError:
    fcntl = None


def get_app_root_dir() -> str:
    """Return the writable application root directory (bundle-adjacent/AppSupport when frozen, repo root otherwise)."""
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if sys.platform == "darwin" and exe_dir.endswith(os.path.join(".app", "Contents", "MacOS")):
            app_parent = os.path.dirname(os.path.dirname(os.path.dirname(exe_dir)))
            if os.access(app_parent, os.W_OK):
                return app_parent
            support_dir = os.path.join(
                os.path.expanduser("~"), "Library", "Application Support", "TaskStudio"
            )
            os.makedirs(support_dir, exist_ok=True)
            return support_dir
        return exe_dir
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_path(relative_path):
    """Resolve bundled or source resource paths."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(get_app_root_dir(), relative_path)


def sanitize_filename(name: str, default: str = "default") -> str:
    """Sanitize a string for safe file or directory naming across platforms."""
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", str(name or "").strip()).strip(" .")
    return cleaned or default


@contextlib.contextmanager
def cross_process_file_lock(lock_path: str):
    """Advisory cross-process exclusive file lock using flock on POSIX."""
    abs_lock = os.path.abspath(lock_path)
    parent = os.path.dirname(abs_lock)
    if parent:
        os.makedirs(parent, exist_ok=True)
    f = open(abs_lock, "a+", encoding="utf-8")
    try:
        if fcntl is not None:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        if fcntl is not None:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        f.close()


def locked_append_text(file_path: str, content: str) -> None:
    """Append text to file_path under POSIX advisory lock and flush immediately."""
    abs_path = os.path.abspath(file_path)
    parent = os.path.dirname(abs_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(abs_path, "a", encoding="utf-8") as f:
        if fcntl is not None:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            f.write(content)
            f.flush()
        finally:
            if fcntl is not None:
                try:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass


def build_new_instance_command(
    project_name: str | None = None,
    settings_path: str | None = None,
    executable_path: str | None = None,
    frozen: bool | None = None,
    platform_name: str | None = None,
) -> list[str]:
    """Build the OS command needed to launch an independent application instance."""
    exe = os.path.abspath(executable_path or sys.executable)
    is_frozen = getattr(sys, "frozen", False) if frozen is None else bool(frozen)
    plat = platform_name or sys.platform

    cli_args: list[str] = []
    if project_name:
        cli_args.extend(["--project", str(project_name)])
    if settings_path:
        cli_args.extend(["--settings", str(settings_path)])

    if is_frozen:
        exe_dir = os.path.dirname(exe)
        if plat == "darwin" and exe_dir.endswith(os.path.join(".app", "Contents", "MacOS")):
            app_bundle = os.path.dirname(os.path.dirname(os.path.dirname(exe)))
            cmd = ["open", "-n", app_bundle]
            if cli_args:
                cmd.extend(["--args", *cli_args])
            return cmd
        return [exe, *cli_args]

    entry_script = os.path.join(get_app_root_dir(), "app.py")
    return [exe, entry_script, *cli_args]


def spawn_new_instance(
    project_name: str | None = None,
    settings_path: str | None = None,
) -> tuple[bool, str]:
    """Launch a new detached instance of the application."""
    try:
        cmd = build_new_instance_command(
            project_name=project_name,
            settings_path=settings_path,
        )
        subprocess.Popen(cmd, close_fds=True, start_new_session=True)
        proj_label = project_name or "默认项目"
        return True, f"已拉起新窗口 [{proj_label}]"
    except Exception as e:
        return False, f"多开新窗口失败: {e}"


def save_google_config(email, app_password):
    config_path = os.path.join(get_app_root_dir(), "config.json")

    email_clean = email.strip()
    pwd_clean = app_password.strip().replace(" ", "")

    if "@gmail.com" not in email_clean.lower():
        return False, "请输入有效的 Gmail 地址"
    if len(pwd_clean) != 16:
        return False, "谷歌应用密码通常为16位，请检查输入"

    try:
        with cross_process_file_lock(config_path + ".lock"):
            gmail_list = []
            if os.path.exists(config_path):
                with open(config_path, "r", encoding="utf-8") as f:
                    try:
                        gmail_list = json.load(f)
                        if not isinstance(gmail_list, list):
                            gmail_list = []
                    except json.JSONDecodeError:
                        gmail_list = []

            found = False
            for item in gmail_list:
                if isinstance(item, dict) and item.get("email") == email_clean:
                    item["code"] = pwd_clean
                    found = True
                    break

            if not found:
                gmail_list.append({
                    "email": email_clean,
                    "code": pwd_clean,
                })

            fd, tmp_path = tempfile.mkstemp(
                prefix=".config_", suffix=".tmp", dir=os.path.dirname(config_path)
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(gmail_list, f, ensure_ascii=False, indent=4)
                os.replace(tmp_path, config_path)
            except Exception:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                raise

        return True, config_path

    except Exception as e:
        return False, f"保存 JSON 失败: {str(e)}"
