"""Servidor local com encerramento cooperativo do próprio worker."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import socket
import sys
import threading
from ctypes import wintypes
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

CODE = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(CODE / "src"))
from shared.infrastructure.local_boundary import (  # noqa: E402
    admit,
    configure_process,
)


def own_identity() -> dict[str, int]:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4)]
    created, exited, system, user = (wintypes.FILETIME() for _ in range(4))
    if not kernel.GetProcessTimes(kernel.GetCurrentProcess(), created, exited, system, user):
        raise OSError(ctypes.get_last_error(), "Não foi possível identificar o próprio processo.")
    return {
        "pid": os.getpid(),
        "birth_filetime": (created.dwHighDateTime << 32) | created.dwLowDateTime,
    }


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        # Os eventos estruturados da aplicação registram resultado sem payload HTTP.
        return


class DesktopServer(WSGIServer):
    allow_reuse_address = False

    def server_bind(self) -> None:
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def get_request(self) -> tuple[socket.socket, tuple[str, int]]:
        connection, address = super().get_request()
        connection.settimeout(8)
        return connection, address


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    channel = parser.add_mutually_exclusive_group(required=True)
    channel.add_argument("--ready", type=Path)
    channel.add_argument("--desktop", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    origin = "GENERATED_SYNTHETIC"
    if args.desktop:
        sys.path.insert(0, str(CODE))
        from scripts.desktop_runtime import desktop_config

        config = desktop_config()
        origin = config.origin
        if args.port != config.port:
            raise ValueError("Porta diferente do perfil autorizado.")
    else:
        configure_process()
    ready = (
        admit(args.ready, slots=frozenset({"validation"}), require_existing=False)
        if args.ready
        else None
    )
    if (ready and ready.exists()) or not 0 <= args.port <= 65535:
        raise ValueError("Use ready novo e porta local válida.")
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.production_local"
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.wsgi import get_wsgi_application
    from django.db import connections

    app = StaticFilesHandler(get_wsgi_application())
    try:
        server = make_server(
            "127.0.0.1",
            args.port,
            app,
            handler_class=QuietHandler,
            server_class=DesktopServer if args.desktop else WSGIServer,
        )
    except OSError as exc:
        if args.desktop and exc.winerror in {10048, 10013}:
            raise SystemExit(42) from None
        raise
    thread = threading.Thread(target=server.serve_forever, daemon=False)
    thread.start()
    try:
        identity = {
            **own_identity(),
            "port": server.server_port,
            "host": "127.0.0.1",
            "code_root": str(CODE),
            "origin": origin,
            "shutdown": "stdin stop/EOF; server shutdown+join+close; actual worker exits",
        }
        if ready:
            with ready.open("x", encoding="utf-8") as output:
                json.dump(identity, output)
        else:
            print(json.dumps(identity), flush=True)
        for command in sys.stdin:
            if command.strip() == "stop":
                break
    finally:
        server.shutdown()
        thread.join(timeout=15)
        server.server_close()
        connections.close_all()
        if thread.is_alive():
            raise RuntimeError("Servidor não encerrou cooperativamente.")


if __name__ == "__main__":
    main()
