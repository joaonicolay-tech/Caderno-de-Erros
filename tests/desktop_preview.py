"""Gate focal opt-in. Executar no candidate sintético com o Python da própria venv."""

from __future__ import annotations

import gc
import json
import os
import queue
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest.mock import Mock, patch

CODE = Path(__file__).absolute().parents[1]
sys.path[:0] = [str(CODE), str(CODE / "src")]
from scripts.desktop_runtime import (  # noqa: E402
    HOST,
    ChromeApp,
    DesktopConfig,
    Session,
    Worker,
    desktop_config,
)
from scripts.desktop_windows import WindowSignal, listener_owner  # noqa: E402


def wait_for(condition: Callable[[], bool], seconds: int = 18) -> None:
    end = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > end:
            raise AssertionError("Tempo de espera excedido.")
        time.sleep(0.05)


class DesktopDesktopPreviewTests(unittest.TestCase):
    config: DesktopConfig

    @classmethod
    def setUpClass(cls) -> None:
        cls.config = desktop_config()
        if listener_owner(cls.config.port) is not None:
            raise RuntimeError("Encerre conscientemente a prévia antes do teste.")

    def session(self, browser: Mock) -> tuple[Session, queue.Queue[str]]:
        events: queue.Queue[str] = queue.Queue()
        session = Session(self.config, events.put, browser)
        thread = threading.Thread(target=session.run, daemon=True)
        thread.start()

        def cleanup() -> None:
            session.stop.set()
            thread.join(20)
            self.assertFalse(thread.is_alive())

        self.addCleanup(cleanup)
        self.assertEqual(events.get(timeout=10), "starting")
        return session, events

    def test_restart_open_stop(self) -> None:
        browser = Mock()
        for _ in range(2):
            session, events = self.session(browser)
            self.assertEqual(events.get(timeout=25), "running")
            owner = listener_owner(self.config.port)
            self.assertIsNotNone(owner)
            session.reopen.set()
            self.assertEqual(events.get(timeout=10), "running")
            self.assertEqual(listener_owner(self.config.port), owner)
            session.stop.set()
            self.assertEqual(events.get(timeout=10), "stopping")
            self.assertEqual(events.get(timeout=15), "stopped")
            self.assertIsNone(listener_owner(self.config.port))
        self.assertEqual(browser.call_count, 4)

    def test_busy_port_never_contacted_or_stopped(self) -> None:
        with socket.socket() as other:
            other.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            other.bind((HOST, self.config.port))
            other.listen()
            browser = Mock()
            _, events = self.session(browser)
            self.assertEqual(events.get(timeout=20), "stopping")
            self.assertEqual(events.get(timeout=10), "occupied")
            self.assertEqual(listener_owner(self.config.port), os.getpid())
            other.settimeout(0.1)
            with self.assertRaises(TimeoutError):
                other.accept()
            browser.assert_not_called()

    def test_legacy_ready_file_and_cooperative_stop(self) -> None:
        with tempfile.TemporaryDirectory(dir=self.config.control / "tmp") as folder:
            ready = Path(folder) / "ready.json"
            with subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    CODE / "scripts/local_server.py",
                    "--ready",
                    ready,
                    "--port",
                    str(self.config.port),
                ],
                stdin=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ) as child:
                assert child.stdin is not None
                try:

                    def ready_document() -> bool:
                        try:
                            return Worker.identify(ready.read_bytes(), self.config).owns(
                                self.config
                            )
                        except (FileNotFoundError, json.JSONDecodeError):
                            return False

                    wait_for(ready_document)
                    self.assertTrue(
                        Worker.identify(ready.read_bytes(), self.config).dashboard_ready(
                            self.config
                        )
                    )
                finally:
                    child.stdin.close()
                self.assertEqual(child.wait(timeout=15), 0)
            self.assertIsNone(listener_owner(self.config.port))

    def test_browser_error_then_retry(self) -> None:
        browser = Mock(side_effect=[FileNotFoundError(), None])
        session, events = self.session(browser)
        self.assertEqual(events.get(timeout=25), "browser_error")
        owner = listener_owner(self.config.port)
        session.reopen.set()
        self.assertEqual(events.get(timeout=10), "running")
        self.assertEqual(listener_owner(self.config.port), owner)

    def test_wrong_identity_never_contacts_dashboard(self) -> None:
        line = {
            "pid": os.getpid(),
            "birth_filetime": 1,
            "origin": "GENERATED_SYNTHETIC",
            "host": HOST,
            "port": self.config.port,
            "code_root": str(self.config.code),
        }
        worker = Worker.identify(json.dumps(line).encode(), self.config)
        with patch("scripts.desktop_runtime.http.client.HTTPConnection") as request:
            self.assertFalse(worker.dashboard_ready(self.config))
            request.assert_not_called()
        for field, value in [
            ("host", "localhost"),
            ("port", 8000),
            ("origin", "REAL_USE"),
            ("code_root", str(self.config.control)),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                Worker.identify(json.dumps({**line, field: value}).encode(), self.config)

    def test_slow_dashboard_keeps_running_session(self) -> None:
        browser = Mock()
        session, events = self.session(browser)
        self.assertEqual(events.get(timeout=25), "running")
        owner = listener_owner(self.config.port)
        with patch.object(Worker, "dashboard_ready", side_effect=TimeoutError):
            session.reopen.set()
            self.assertEqual(events.get(timeout=10), "panel_busy")
        self.assertEqual(listener_owner(self.config.port), owner)
        session.reopen.set()
        self.assertEqual(events.get(timeout=10), "running")

    def test_supervisor_disappears_pipe_eof(self) -> None:
        result = subprocess.run(
            [sys.executable, "-I", "-B", __file__, "--lose-supervisor"],
            capture_output=True,
            timeout=25,
            check=True,
        )
        self.assertIn(b"ready", result.stdout)
        wait_for(lambda: listener_owner(self.config.port) is None)

    def test_worker_lost(self) -> None:
        events: queue.Queue[str] = queue.Queue()
        session = Session(self.config, events.put, Mock())
        child = session._start()
        self.addCleanup(child.wait, 20)
        assert child.stdin is not None
        self.addCleanup(child.stdin.close)
        with patch.object(session, "_start", return_value=child):
            thread = threading.Thread(target=session.run, daemon=True)
            thread.start()
            self.assertEqual(events.get(timeout=15), "starting")
            self.assertEqual(events.get(timeout=20), "running")
            child.stdin.write(b"stop\n")  # saída real do próprio worker fora do fluxo da janela
            child.stdin.flush()
            self.assertEqual(events.get(timeout=15), "stopping")
            self.assertEqual(events.get(timeout=15), "lost")
            thread.join(5)

    def test_denied_profile_and_incomplete_dashboard(self) -> None:
        with (
            patch.dict(os.environ, {"CEI_PRODUCTION_LOCAL_DB": "recusado"}),
            self.assertRaises(ValueError),
        ):
            desktop_config()
        with patch("scripts.desktop_runtime.Worker.dashboard_ready", return_value=False):
            browser = Mock()
            _, events = self.session(browser)
            self.assertEqual(events.get(timeout=20), "stopping")
            self.assertEqual(events.get(timeout=10), "unready")
            browser.assert_not_called()
        self.assertIsNone(listener_owner(self.config.port))

    def test_window_minimize_duplicate_restore_confirm_cancel_and_stop(self) -> None:
        self.addCleanup(gc.collect)  # Libera os objetos Tcl na thread da interface.
        launcher_class = runpy.run_path(str(CODE / "scripts/mesa.pyw"))["Launcher"]
        root = tk.Tk()
        signal = WindowSignal(self.config.control)
        self.addCleanup(signal.close)
        self.assertTrue(signal.first)
        with patch.object(
            Session, "__init__", autospec=True, side_effect=self._mock_browser_session
        ):
            gui = launcher_class(root, self.config, signal)

        def running() -> bool:
            root.update()
            return bool(gui.state == "running")

        try:
            wait_for(running)
            owner = listener_owner(self.config.port)
            root.iconify()
            root.update()
            self.assertEqual(root.state(), "iconic")
            second = subprocess.run(
                [CODE / ".venv/Scripts/pythonw.exe", "-I", "-B", CODE / "scripts/mesa.pyw"],
                timeout=15,
                check=True,
            )
            self.assertEqual(second.returncode, 0)

            def restored() -> bool:
                root.update()
                return root.state() == "normal"

            wait_for(restored)
            self.assertEqual(listener_owner(self.config.port), owner)
            with patch("tkinter.messagebox.askyesno", return_value=False):
                gui.close()
            self.assertEqual(listener_owner(self.config.port), owner)
            with patch("tkinter.messagebox.askyesno", return_value=True):
                gui.stop_button.invoke()

            def ended() -> bool:
                root.update()
                return bool(gui.state == "stopped")

            wait_for(ended)
            self.assertIsNone(listener_owner(self.config.port))
        finally:
            if gui.session:
                gui.session.stop.set()
            root.destroy()

    _real_init = staticmethod(Session.__init__)

    def _mock_browser_session(
        self,
        instance: Session,
        config: DesktopConfig,
        report: Callable[[str], None],
        browse: Callable[[DesktopConfig], None],
        close_browser: Callable[[], None],
    ) -> None:
        self._real_init(instance, config, report, Mock())

    def test_browser_close_error_leaves_server_stopped(self) -> None:
        events: queue.Queue[str] = queue.Queue()

        def refuse() -> None:
            self.assertIsNone(listener_owner(self.config.port))
            raise OSError("Janela sintética sem identificação.")

        session = Session(self.config, events.put, Mock(), refuse)
        thread = threading.Thread(target=session.run, daemon=True)
        thread.start()
        try:
            self.assertEqual(events.get(timeout=10), "starting")
            self.assertEqual(events.get(timeout=25), "running")
            session.stop.set()
            self.assertEqual(events.get(timeout=10), "stopping")
            self.assertEqual(events.get(timeout=15), "closing_browser")
            self.assertEqual(events.get(timeout=10), "browser_close_error")
        finally:
            session.stop.set()
            thread.join(20)

    def test_reopen_waits_for_previous_chrome_profile(self) -> None:
        chrome = ChromeApp()
        previous = Mock()
        previous.poll.return_value = None
        chrome.process = previous
        chrome.frame = 100
        reopened = Mock()
        reopened.poll.return_value = None

        def release_profile(*, timeout: float) -> int:
            if timeout < 4:
                raise subprocess.TimeoutExpired("chrome", timeout)
            return 0

        previous.wait.side_effect = release_profile
        with (
            patch.object(chrome.windows, "belongs_to", return_value=False),
            patch.object(chrome.windows, "visible_frames", return_value=[200]),
            patch("scripts.desktop_runtime._launch_chrome", return_value=reopened) as launch,
        ):
            chrome.open(self.config)
        launch.assert_called_once_with(self.config)
        self.assertIs(chrome.process, reopened)
        self.assertEqual(chrome.frame, 200)

    def test_real_chrome_closes_only_its_window_after_server(self) -> None:
        launcher_class = runpy.run_path(str(CODE / "scripts/mesa.pyw"))["Launcher"]
        signal = WindowSignal(self.config.control)
        self.addCleanup(signal.close)
        self.addCleanup(gc.collect)
        self.assertTrue(signal.first)
        with tempfile.TemporaryDirectory(
            dir=self.config.control / "tmp", ignore_cleanup_errors=True
        ) as folder:
            control = Path(folder)
            config = DesktopConfig(self.config.code, control, self.config.port)
            other_config = DesktopConfig(self.config.code, control / "outro", self.config.port)
            other_config.control.mkdir()
            other = ChromeApp()
            root = tk.Tk()
            gui = launcher_class(root, config, signal)
            destroyed = False

            def on_destroy(event: tk.Event[tk.Misc]) -> None:
                nonlocal destroyed
                if event.widget is root:
                    destroyed = True

            def running() -> bool:
                root.update()
                return bool(gui.state == "running")

            root.bind("<Destroy>", on_destroy)
            try:
                wait_for(running)
                owner = listener_owner(config.port)
                browser = gui.chrome.process
                frame = gui.chrome.frame
                assert browser is not None and frame is not None
                other.open(other_config)  # Mesmo painel e título, outro perfil e outro PID.
                assert other.frame is not None and other.process is not None
                other_frame, other_pid = other.frame, other.process.pid
                gui.chrome.windows.request_close(frame, browser.pid)
                wait_for(lambda: not bool(gui.chrome.windows.belongs_to(frame, browser.pid)))
                self.assertEqual(listener_owner(config.port), owner)
                gui.open_button.invoke()

                def reopens() -> bool:
                    return (
                        running()
                        and gui.chrome.process is not browser
                        and gui.chrome.frame is not None
                    )

                wait_for(reopens)
                reopened = gui.chrome.frame
                reopened_pid = gui.chrome.process.pid
                self.assertTrue(gui.chrome.windows.belongs_to(reopened, reopened_pid))
                gui.open_button.invoke()
                wait_for(lambda: not gui.session.reopen.is_set())
                self.assertEqual(gui.chrome.windows.visible_frames(reopened_pid), [reopened])
                with patch("tkinter.messagebox.askyesno", return_value=False):
                    gui.stop_button.invoke()
                self.assertEqual(listener_owner(config.port), owner)
                self.assertTrue(gui.chrome.windows.belongs_to(reopened, reopened_pid))

                def close_window() -> None:
                    self.assertIsNone(listener_owner(config.port))
                    gui.chrome.close()

                gui.session.close_browser = close_window
                with patch("tkinter.messagebox.askyesno", return_value=True):
                    gui.stop_button.invoke()

                def launcher_closed() -> bool:
                    root.update()
                    return destroyed

                wait_for(launcher_closed)
                self.assertFalse(gui.chrome.windows.belongs_to(reopened, reopened_pid))
                self.assertTrue(other.windows.belongs_to(other_frame, other_pid))
            finally:
                if not destroyed:
                    if gui.session:
                        gui.session.stop.set()
                    root.destroy()
                other.close()
                # Neste teste, os dois perfis são descartáveis e só têm uma janela cada.
                for process in (gui.chrome.process, other.process):
                    if process is not None:
                        process.wait(10)


if __name__ == "__main__":
    if sys.argv[1:] == ["--lose-supervisor"]:

        def lose(state: str) -> None:
            if state == "running":
                print("ready", flush=True)
                os._exit(0)

        Session(desktop_config(), lose, Mock()).run()
        sys.exit(1)
    unittest.main(verbosity=2)
