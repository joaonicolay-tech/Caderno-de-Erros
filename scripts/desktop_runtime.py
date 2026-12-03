"""Supervisão da Mesa de Estudos. Um único dono do pipe de controle por execução."""

import http.client
import json
import os
import queue
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from scripts.desktop_windows import ChromeWindows, listener_owner, same_live_worker

CODE = Path(__file__).absolute().parents[1]
HOST = "127.0.0.1"
PREVIEW_PORT = 8765
PERSONAL_PORT = 8000


@dataclass(frozen=True)
class DesktopConfig:
    code: Path
    control: Path
    port: int = PREVIEW_PORT
    origin: str = "GENERATED_SYNTHETIC"

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}/"


def desktop_config() -> DesktopConfig:
    if Path(sys.executable).parent != CODE / ".venv/Scripts":
        raise ValueError("Abra o atalho da instalação correspondente.")
    if sys.version_info[:3] != (3, 13, 15):
        raise ValueError("Versão do Python diferente da instalação qualificada.")
    from shared.infrastructure import local_boundary as boundary

    if any(key in os.environ for key in ("CEI_SECRET_KEY", "PYTHONPATH")):
        raise ValueError("Configuração externa recusada.")
    value = boundary.marker()
    if CODE.name == "candidate":
        if value["user_enabled"] is not False or value.get("data_origin") != "GENERATED_SYNTHETIC":
            raise ValueError("Esta prévia exige uma instância sintética.")
        boundary.configure_process()
        return DesktopConfig(CODE, boundary.admit(boundary.ROOT / "validation"))
    if value["user_enabled"] is not True or value.get("activation_purpose") not in {
        "REAL_USE",
        "SYNTHETIC_REHEARSAL",
    }:
        raise ValueError("O artefato instalado exige sua própria autorização.")
    boundary.configure_process()
    control = boundary.runtime_temporary_dir().parent
    personal = value["activation_purpose"] == "REAL_USE"
    return DesktopConfig(
        CODE,
        control,
        PERSONAL_PORT if personal else PREVIEW_PORT,
        "REAL_USE" if personal else "GENERATED_SYNTHETIC",
    )


def _launch_chrome(config: DesktopConfig) -> subprocess.Popen[bytes]:
    from shared.infrastructure.local_boundary import directory

    for folder in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(folder)
        if root:
            chrome = Path(root) / "Google/Chrome/Application/chrome.exe"
            if chrome.is_file():
                break
    else:
        raise FileNotFoundError("Chrome indisponível.")
    profile = directory(config.control / "chrome-mesa")
    return subprocess.Popen(  # noqa: S603 -- executável do Chrome, argumentos separados
        [
            chrome,
            f"--user-data-dir={profile}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-sync",
            "--disable-background-mode",
            f"--app={config.url}",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )


class ChromeApp:
    def __init__(self) -> None:
        self.windows = ChromeWindows()
        self.process: subprocess.Popen[bytes] | None = None
        self.frame: int | None = None
        self.untracked_launch = False

    def _frame_exists(self, browser: subprocess.Popen[bytes], frame: int) -> bool:
        return browser.poll() is None and self.windows.belongs_to(frame, browser.pid)

    def open(self, config: DesktopConfig) -> None:
        if self.process is not None:
            if self.frame is not None and self._frame_exists(self.process, self.frame):
                self.windows.activate(self.frame, self.process.pid)
                return
            # O fechamento manual normalmente faz o Chrome sair; aguarde antes de relançar.
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired as exc:
                raise OSError("O perfil do CEI ainda está em uso.") from exc

        self.frame = None
        browser = self.process = _launch_chrome(config)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status = browser.poll()
            if status is not None:
                # Um retorno zero também pode significar redirecionamento a outro Chrome.
                self.untracked_launch |= status == 0
                break
            frames = self.windows.visible_frames(browser.pid)
            if len(frames) == 1:
                self.frame = frames[0]
                return
            if len(frames) > 1:
                break
            time.sleep(0.1)
        raise OSError("Não foi possível identificar uma única janela própria do CEI.")

    def close(self) -> None:
        browser, frame = self.process, self.frame
        if browser is not None and frame is not None:
            if self._frame_exists(browser, frame):
                self.windows.request_close(frame, browser.pid)
                deadline = time.monotonic() + 5
                while self._frame_exists(browser, frame):
                    if time.monotonic() >= deadline:
                        raise OSError("A janela do CEI ainda está aberta.")
                    time.sleep(0.1)
            self.frame = None
        elif browser is not None and browser.poll() is None:
            raise OSError("A janela do CEI não foi identificada.")
        if self.untracked_launch:
            raise OSError("O navegador pode ter encaminhado a abertura a outro processo.")


@dataclass(frozen=True)
class Worker:
    pid: int
    birth: int

    @classmethod
    def identify(cls, line: bytes, config: DesktopConfig) -> "Worker":
        data = json.loads(line)
        if (
            data["host"] != HOST
            or data["port"] != config.port
            or Path(data["code_root"]) != config.code
            or data["origin"] != config.origin
        ):
            raise ValueError("Identidade divergente.")
        return cls(data["pid"], data["birth_filetime"])

    def owns(self, config: DesktopConfig) -> bool:
        return same_live_worker(self.pid, self.birth) and listener_owner(config.port) == self.pid

    def dashboard_ready(self, config: DesktopConfig) -> bool:
        if not self.owns(config):
            return False
        connection = http.client.HTTPConnection(HOST, config.port, timeout=4)
        try:
            connection.request("GET", "/")
            response = connection.getresponse()
            return (
                response.status == 200
                and b"Mesa de Estudos" in response.read(262144)
                and self.owns(config)
            )
        finally:
            connection.close()


def _read_identity(stream: BinaryIO, lines: "queue.Queue[bytes]") -> None:
    with stream:
        lines.put(stream.readline(4096))


class Session:
    def __init__(
        self,
        config: DesktopConfig,
        report: Callable[[str], None],
        browse: Callable[[DesktopConfig], None],
        close_browser: Callable[[], None] | None = None,
    ) -> None:
        self.config = config
        self.report = report
        self.browse = browse
        self.close_browser = close_browser
        self.stop = threading.Event()
        self.reopen = threading.Event()

    def _start(self) -> subprocess.Popen[bytes]:
        return subprocess.Popen(  # noqa: S603 -- ambiente e worker fixos da instância admitida
            [
                self.config.code / ".venv/Scripts/python.exe",
                "-I",
                "-B",
                self.config.code / "scripts/local_server.py",
                "--desktop",
                "--port",
                str(self.config.port),
            ],
            cwd=self.config.code,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )

    def _await_worker(self, child: subprocess.Popen[bytes]) -> Worker | None:
        lines: queue.Queue[bytes] = queue.Queue()
        if child.stdout is None:
            raise OSError("Canal de prontidão ausente.")
        threading.Thread(target=_read_identity, args=(child.stdout, lines), daemon=True).start()
        deadline = time.monotonic() + 40
        while not self.stop.is_set() and time.monotonic() < deadline:
            try:
                line = lines.get(timeout=0.15)
            except queue.Empty:
                continue
            if not line:
                return None
            return Worker.identify(line, self.config)
        return None

    def _supervise(self, child: subprocess.Popen[bytes]) -> str:
        worker = self._await_worker(child)
        if self.stop.is_set():
            return "stopped"
        if worker is None:
            return "unready"
        confirmed = False
        self.reopen.set()
        while not self.stop.is_set():
            if child.poll() is not None or not same_live_worker(worker.pid, worker.birth):
                return "lost"
            if self.reopen.is_set():
                self.reopen.clear()
                try:
                    ready = worker.dashboard_ready(self.config)
                except (OSError, http.client.HTTPException):
                    ready = False
                if not ready:
                    if confirmed and worker.owns(self.config):
                        self.report("panel_busy")
                        continue
                    return "unready"
                confirmed = True
                if self.stop.is_set():
                    break
                try:
                    self.browse(self.config)
                except (OSError, ValueError):
                    self.report("browser_error")
                else:
                    self.report("running")
            self.stop.wait(0.3)
        return "stopped"

    def run(self) -> None:
        self.report("starting")
        result = "failed"
        try:
            child = self._start()
            try:
                result = self._supervise(child)
            finally:
                self.report("stopping")
                if child.stdin is not None:
                    try:
                        child.stdin.write(b"stop\n")
                        child.stdin.flush()
                    except OSError:
                        pass
                    finally:
                        try:
                            child.stdin.close()
                        except OSError:
                            pass
                try:
                    child.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    self.report("waiting")
                    child.wait()  # Janela continua responsiva; nunca encerra outro PID.
                if child.returncode == 42:
                    result = "occupied"
                elif result == "stopped" and child.returncode:
                    result = "failed"
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            result = "failed"
        if result == "stopped" and self.close_browser is not None:
            self.report("closing_browser")
            try:
                self.close_browser()
            except OSError:
                result = "browser_close_error"
        self.report(result)
