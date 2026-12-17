"""U 盘便携启动器（设计 §3）。

双击 PetGarden.exe 后：启动画面 → 单实例检查 → 路径锚定/可写自检 →
数据自检（在 create_app 内）→ 127.0.0.1 随机端口起服务（带启动令牌）→
pywebview 全屏窗口（WebView2 缺失降级 Edge 应用模式，再降级默认浏览器）→
退出按钮/关窗口走安全收尾（停服务、退出备份、清会话标记、释放互斥锁）。

所有失败路径给教师可懂文案，技术细节写 data/logs/。
"""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import logging
import os
import platform
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from petgarden import paths
from petgarden.config import Settings
from petgarden.errors import PortableError, teacher_message
from petgarden.logging_setup import setup_logging
from petgarden.services import snapshots

logger = logging.getLogger("petgarden.launcher")

WINDOW_TITLE = "PetGarden 班级宠物园"


# ---------------------------------------------------------------- 单实例
class SingleInstance:
    """Windows 命名互斥锁（含 exe 目录哈希：不同 U 盘可各开一个）。

    非 Windows 平台用锁文件兜底（开发/测试）。
    """

    def __init__(self, anchor: Path, runtime_dir: Path) -> None:
        digest = hashlib.sha256(str(anchor.resolve()).encode("utf-8")).hexdigest()[:16]
        self.mutex_name = f"Global\\PetGarden-{digest}"
        self.runtime_dir = runtime_dir
        self._handle = None
        self._lock_fd: int | None = None
        self.acquired = False

    def acquire(self) -> bool:
        if sys.platform == "win32":
            return self._acquire_windows()
        return self._acquire_file()

    def _acquire_windows(self) -> bool:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.CreateMutexW(None, False, self.mutex_name)
        if not handle:
            return False
        already = kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS
        if already:
            kernel32.CloseHandle(handle)
            return False
        self._handle = handle
        self.acquired = True
        return True

    def _acquire_file(self) -> bool:
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        lock_path = self.runtime_dir / "instance.lock"
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            # 残留锁：进程已死则接管
            try:
                pid = int(lock_path.read_text(encoding="utf-8").strip() or "0")
                os.kill(pid, 0)
                return False  # 进程还活着
            except (ValueError, ProcessLookupError, PermissionError, OSError):
                lock_path.unlink(missing_ok=True)
                return self._acquire_file()
        os.write(fd, str(os.getpid()).encode())
        self._lock_fd = fd
        self._lock_path = lock_path
        self.acquired = True
        return True

    def release(self) -> None:
        if sys.platform == "win32" and self._handle:
            import ctypes

            ctypes.windll.kernel32.CloseHandle(self._handle)  # type: ignore[attr-defined]
            self._handle = None
        if self._lock_fd is not None:
            try:
                os.close(self._lock_fd)
                self._lock_path.unlink(missing_ok=True)
            except OSError:
                pass
            self._lock_fd = None
        self.acquired = False


def wake_existing_window() -> bool:
    """把已运行实例的窗口唤到前台（Windows）。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if not hwnd:
            return False
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- 提示框/启动画面
def show_teacher_message(message: str) -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, message, "PetGarden", 0x40)  # type: ignore[attr-defined]
            return
        except Exception:
            pass
    print(message)


class Splash:
    """原生启动画面：不等服务先给反馈，防重复双击。tkinter 不可用时静默跳过。"""

    def __init__(self) -> None:
        self._root = None
        self._label = None
        try:
            import tkinter as tk

            self._root = tk.Tk()
            self._root.title("PetGarden")
            self._root.overrideredirect(True)
            width, height = 420, 220
            x = (self._root.winfo_screenwidth() - width) // 2
            y = (self._root.winfo_screenheight() - height) // 2
            self._root.geometry(f"{width}x{height}+{x}+{y}")
            self._root.configure(bg="#faf6ec")
            tk.Label(
                self._root, text="🌱 PetGarden", font=("Microsoft YaHei UI", 26, "bold"),
                bg="#faf6ec", fg="#3e5a42",
            ).pack(pady=(48, 8))
            self._label = tk.Label(
                self._root, text="正在打开宠物园…", font=("Microsoft YaHei UI", 14),
                bg="#faf6ec", fg="#5f665d",
            )
            self._label.pack()
            self._root.update()
        except Exception:
            self._root = None

    def set_text(self, text: str) -> None:
        if self._root is not None and self._label is not None:
            with contextlib.suppress(Exception):
                self._label.configure(text=text)
                self._root.update()

    def close(self) -> None:
        if self._root is not None:
            with contextlib.suppress(Exception):
                self._root.destroy()
            self._root = None


# ---------------------------------------------------------------- Edge 降级
def find_edge() -> Path | None:
    if sys.platform != "win32":
        return None
    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe",
        ) as key:
            value, _ = winreg.QueryValueEx(key, None)
            if value and Path(value).is_file():
                return Path(value)
    except OSError:
        pass
    return None


def edge_args(edge: Path, url: str, profile_dir: Path) -> list[str]:
    return [
        str(edge),
        f"--app={url}",
        "--kiosk",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-sync",
        "--disable-features=Translate,msEdgeSidebarV2",
    ]


def find_window_by_title(title: str) -> int | None:
    """按标题找顶层窗口句柄（Windows）；找不到返回 None。"""
    if sys.platform != "win32":
        return None
    with contextlib.suppress(Exception):
        import ctypes

        hwnd = ctypes.windll.user32.FindWindowW(None, title)
        return int(hwnd) if hwnd else None
    return None


def window_alive(hwnd: int) -> bool:
    if sys.platform != "win32":
        return False
    with contextlib.suppress(Exception):
        import ctypes

        return bool(ctypes.windll.user32.IsWindow(hwnd))
    return False


# ---------------------------------------------------------------- 启动流程
class PortableRuntime:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.token = secrets.token_urlsafe(32)
        settings.launch_token = self.token
        self.port: int | None = None
        self.server = None
        self.server_thread: threading.Thread | None = None
        self.shutdown_event = threading.Event()
        self.window = None
        self.edge_process: subprocess.Popen | None = None
        self.edge_profile: Path | None = None
        self.db_mtime_at_start: float | None = None
        self._shutdown_started = False

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?t={self.token}"

    def start_server(self) -> None:
        import uvicorn

        from petgarden.main import create_app

        app = create_app(self.settings)
        app.state.shutdown_callback = self.request_shutdown
        # 先绑 0 端口拿到系统分配的空闲端口，永不冲突、老师不见端口概念
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        # log_config=None：不用 uvicorn 默认 dictConfig。windowed exe 里
        # sys.stdout/stderr 为 None，其 DefaultFormatter 会访问
        # sys.stderr.isatty() 直接崩溃；日志由 setup_logging 的文件
        # handler 接管（uvicorn logger 已在那里挂好）。
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=self.port,
            log_level="warning",
            log_config=None,
            access_log=False,
        )
        self.server = uvicorn.Server(config)
        self.server_thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [sock]}, daemon=True, name="petgarden-server"
        )
        self.server_thread.start()
        self._wait_healthy()

    def _wait_healthy(self, timeout: float = 15.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
                conn.request("GET", "/api/health", headers={"x-petgarden-token": self.token})
                resp = conn.getresponse()
                resp.read()
                conn.close()
                if resp.status == 200:
                    return
            except OSError:
                time.sleep(0.15)
        raise PortableError("START_FAILED", teacher_message("START_FAILED"))

    def request_shutdown(self) -> None:
        """退出按钮/关窗口统一收尾路径（设计 §3.3）。"""
        if self._shutdown_started:
            return
        self._shutdown_started = True
        threading.Thread(target=self._shutdown, daemon=True, name="petgarden-shutdown").start()

    def _shutdown(self) -> None:
        logger.info("shutdown requested")
        if self.server is not None:
            self.server.should_exit = True
            if self.server_thread is not None:
                self.server_thread.join(timeout=5)
        # 本次有数据变更则退出备份（失败不阻塞退出）
        try:
            db_path = self.settings.db_path
            if db_path.is_file() and (
                self.db_mtime_at_start is None
                or db_path.stat().st_mtime > self.db_mtime_at_start
            ):
                snapshots.create_snapshot(db_path, self.settings.backups_dir, "exit")
        except Exception:
            logger.exception("exit backup failed (non-fatal)")
        if self.edge_process is not None and self.edge_process.poll() is None:
            self._kill_edge()
        if self.window is not None:
            with contextlib.suppress(Exception):
                self.window.destroy()
        self.shutdown_event.set()

    def _kill_edge(self) -> None:
        """结束 Edge 降级窗口。Popen 句柄只是启动/转交进程，不可靠；
        按 --user-data-dir 匹配真实进程，且只匹配本程序的 profile，
        不误杀老师自己打开的 Edge。"""
        if sys.platform == "win32" and self.edge_profile is not None:
            profile = str(self.edge_profile).replace("'", "''")
            script = (
                "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
                f"Where-Object {{ $_.CommandLine -like '*--user-data-dir={profile}*' }} | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
            )
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", script],
                    capture_output=True, timeout=15, check=False,
                )
            return
        proc = self.edge_process
        if proc is not None:
            with contextlib.suppress(OSError):
                proc.terminate()

    def open_window(self, splash: Splash) -> str:
        """打开全屏窗口，返回实际形态：webview / edge / browser。"""
        splash.set_text("正在进入课堂…")
        try:
            import webview
        except ImportError:
            webview = None
        if webview is not None:
            try:
                window = webview.create_window(
                    WINDOW_TITLE, self.url, fullscreen=True, text_select=False
                )
                self.window = window

                def on_closing() -> bool:
                    if self._shutdown_started:
                        return True
                    # 拦截关窗口，交给前端弹确认（退出按钮同一路径）
                    try:
                        window.evaluate_js(
                            "window.dispatchEvent(new CustomEvent('petgarden:request-exit'))"
                        )
                    except Exception:
                        self.request_shutdown()
                    return False

                window.events.closing += on_closing
                splash.close()
                webview.start()
                # 窗口被销毁后确保收尾完成
                if not self._shutdown_started:
                    self.request_shutdown()
                self.shutdown_event.wait(timeout=10)
                return "webview"
            except Exception:
                logger.exception("pywebview failed, falling back to Edge")
                self.window = None
        edge = find_edge()
        if edge is not None:
            profile = self.settings.runtime_dir / "browser-profile"
            profile.mkdir(parents=True, exist_ok=True)
            self.edge_profile = profile
            self.edge_process = subprocess.Popen(edge_args(edge, self.url, profile))
            splash.close()
            logger.info("window mode: edge app fallback")
            # Edge 的 Popen 进程常在转交后提前退出，不能用它判断窗口关闭
            # （实机事故：0.5 秒误判关窗停服务，页面主体空白）。
            # 改为监测标题为 WINDOW_TITLE 的真实窗口：出现过又消失才收尾；
            # 一直找不到窗口也不停服务，等退出按钮触发。
            hwnd: int | None = None
            deadline = time.monotonic() + 20.0
            while not self.shutdown_event.is_set():
                if hwnd is None:
                    hwnd = find_window_by_title(WINDOW_TITLE)
                    if hwnd is not None:
                        logger.info("edge window found hwnd=%s", hwnd)
                    elif time.monotonic() > deadline:
                        logger.warning("edge window not found by title; serving until exit button")
                        break
                elif not window_alive(hwnd):
                    logger.info("edge window closed")
                    if not self._shutdown_started:
                        self.request_shutdown()
                    break
                self.shutdown_event.wait(timeout=0.5)
            while not self.shutdown_event.wait(timeout=0.5):
                pass
            return "edge"
        # 最后降级：默认浏览器（功能完整，全屏需老师点页面内按钮）
        splash.close()
        logger.info("window mode: default browser fallback")
        webbrowser.open(self.url)
        try:
            while not self.shutdown_event.wait(timeout=0.5):
                pass
        except KeyboardInterrupt:
            self.request_shutdown()
            self.shutdown_event.wait(timeout=10)
        return "browser"


def _check_platform() -> None:
    if sys.platform == "win32" and platform.machine().lower() not in ("amd64", "x86_64"):
        raise PortableError("UNSUPPORTED", teacher_message("UNSUPPORTED"))


def ensure_std_streams() -> None:
    """windowed exe（console=False）里 sys.stdout/stderr 为 None。

    任何第三方库 print 或访问 .isatty() 都会崩；启动最开头重绑到
    devnull 兜底（isatty() 返回 False）。真实日志走 data/logs 文件。
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 进程级兜底流
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 进程级兜底流


def hide_internal_dir(anchor: Path) -> None:
    """把 _internal 设为隐藏（zip 解压会丢隐藏属性，启动时补上）。

    老师只看到 exe + data + 使用说明；失败不影响运行。
    """
    if sys.platform != "win32":
        return
    target = anchor / "_internal"
    if not target.is_dir():
        return
    with contextlib.suppress(Exception):
        import ctypes

        FILE_ATTRIBUTE_HIDDEN = 0x02
        ctypes.windll.kernel32.SetFileAttributesW(str(target), FILE_ATTRIBUTE_HIDDEN)


def main() -> int:
    ensure_std_streams()
    anchor = paths.app_anchor_dir()
    hide_internal_dir(anchor)
    settings = Settings()
    splash = Splash()
    instance: SingleInstance | None = None
    session_marker: Path | None = None
    try:
        _check_platform()
        if paths.is_frozen() and not (anchor / "_internal").is_dir():
            raise PortableError("INCOMPLETE", teacher_message("INCOMPLETE"))
        settings.ensure_dirs()
        setup_logging(settings.logs_dir)
        if not paths.check_writable(settings.data_dir):
            raise PortableError("READONLY", teacher_message("READONLY"))

        instance = SingleInstance(anchor, settings.runtime_dir)
        if not instance.acquire():
            splash.close()
            if not wake_existing_window():
                show_teacher_message("宠物园已经打开啦，在任务栏里找找它的窗口。")
            return 0

        # 异常退出检测：上次会话标记残留 = 没正常关闭
        session_marker = settings.runtime_dir / "session.json"
        abnormal = session_marker.exists()
        session_marker.write_text(
            json.dumps({"pid": os.getpid(), "started_at": time.time(), "version": settings.version}),
            encoding="utf-8",
        )
        if abnormal:
            settings.startup_notice = "上次好像没正常关闭，数据已检查，可以放心上课。"
            logger.warning("previous session ended abnormally")

        lock_info = settings.runtime_dir / "lock.json"
        lock_info.write_text(
            json.dumps({"pid": os.getpid(), "version": settings.version}), encoding="utf-8"
        )

        runtime = PortableRuntime(settings)
        if settings.db_path.is_file():
            runtime.db_mtime_at_start = settings.db_path.stat().st_mtime
        splash.set_text("正在检查数据…")
        runtime.start_server()
        lock_info.write_text(
            json.dumps(
                {"pid": os.getpid(), "port": runtime.port, "version": settings.version}
            ),
            encoding="utf-8",
        )
        logger.info("portable runtime ready port=%s", runtime.port)
        mode = runtime.open_window(splash)
        logger.info("window closed mode=%s", mode)
        return 0
    except PortableError as exc:
        logger.error("portable start failed code=%s", exc.code)
        splash.close()
        show_teacher_message(exc.message)
        return 1
    except OSError as exc:
        logger.exception("portable start os error")
        splash.close()
        code = "NO_SPACE" if getattr(exc, "errno", None) == 28 else "START_FAILED"
        show_teacher_message(teacher_message(code))
        return 1
    except Exception:
        logger.exception("portable start failed")
        splash.close()
        show_teacher_message(teacher_message("START_FAILED"))
        return 1
    finally:
        splash.close()
        if session_marker is not None:
            session_marker.unlink(missing_ok=True)
        if instance is not None:
            instance.release()


if __name__ == "__main__":
    raise SystemExit(main())
