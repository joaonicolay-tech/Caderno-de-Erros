"""Pequenas consultas Win32 de identidade e sinalização na sessão interativa."""

import ctypes
import hashlib
import socket
import struct
from ctypes import wintypes
from pathlib import Path


def _kernel() -> ctypes.WinDLL:
    lib = ctypes.WinDLL("kernel32", use_last_error=True)
    lib.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    lib.CreateEventW.restype = wintypes.HANDLE
    lib.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    lib.OpenProcess.restype = wintypes.HANDLE
    lib.GetProcessTimes.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4)]
    lib.CloseHandle.argtypes = lib.SetEvent.argtypes = [wintypes.HANDLE]
    lib.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    return lib


class WindowSignal:
    """Um segundo atalho acorda a primeira janela. O último handle libera o nome."""

    def __init__(self, code: Path) -> None:
        self.lib = _kernel()
        key = hashlib.sha256(str(code).casefold().encode()).hexdigest()
        ctypes.set_last_error(0)
        self.handle = self.lib.CreateEventW(None, False, False, f"Local\\CEI.Desktop.{key}")
        error = ctypes.get_last_error()
        if not self.handle:
            raise ctypes.WinError(error)
        self.first = error != 183
        if not self.first and not self.lib.SetEvent(self.handle):
            self.close()
            raise OSError("Falha ao chamar a janela existente.")

    def requested(self) -> bool:
        return int(self.lib.WaitForSingleObject(self.handle, 0)) == 0

    def close(self) -> None:
        self.lib.CloseHandle(self.handle)


class ChromeWindows:
    """Opera somente sobre janelas Chrome vinculadas ao PID informado."""

    def __init__(self) -> None:
        self.lib = ctypes.WinDLL("user32", use_last_error=True)
        self.callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.lib.EnumWindows.argtypes = [self.callback, wintypes.LPARAM]
        self.lib.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.DWORD),
        ]
        self.lib.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.lib.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
        self.lib.GetWindow.restype = wintypes.HWND
        for name in ("IsWindowVisible", "IsIconic", "SetForegroundWindow"):
            getattr(self.lib, name).argtypes = [wintypes.HWND]
        self.lib.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
        self.lib.PostMessageW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]

    def belongs_to(self, window: int, pid: int) -> bool:
        owner = wintypes.DWORD()
        self.lib.GetWindowThreadProcessId(window, ctypes.byref(owner))
        kind = ctypes.create_unicode_buffer(64)
        return (
            owner.value == pid
            and bool(self.lib.GetClassNameW(window, kind, len(kind)))
            and kind.value == "Chrome_WidgetWin_1"
        )

    def visible_frames(self, pid: int) -> list[int]:
        windows: list[int] = []

        def collect(window: int, _: int) -> bool:
            if (
                self.belongs_to(window, pid)
                and self.lib.IsWindowVisible(window)
                and not self.lib.GetWindow(window, 4)  # GW_OWNER: exclui diálogos.
            ):
                windows.append(window)
            return True

        if not self.lib.EnumWindows(self.callback(collect), 0):
            raise OSError("Não foi possível localizar a janela do Chrome.")
        return windows

    def activate(self, window: int, pid: int) -> None:
        if self.belongs_to(window, pid):
            if self.lib.IsIconic(window):
                self.lib.ShowWindowAsync(window, 9)  # SW_RESTORE
            self.lib.SetForegroundWindow(window)

    def request_close(self, window: int, pid: int) -> None:
        if self.belongs_to(window, pid) and not self.lib.PostMessageW(window, 0x0010, 0, 0):
            raise OSError("O Chrome recusou o pedido de fechamento da janela.")


def same_live_worker(pid: int, birth: int) -> bool:
    lib = _kernel()
    handle = lib.OpenProcess(0x1000 | 0x100000, False, pid)  # query limited + synchronize
    if not handle:
        return False
    try:
        created, exited, system, user = (wintypes.FILETIME() for _ in range(4))
        if not lib.GetProcessTimes(handle, created, exited, system, user):
            return False
        return (
            (created.dwHighDateTime << 32) | created.dwLowDateTime
        ) == birth and lib.WaitForSingleObject(handle, 0) == 258
    finally:
        lib.CloseHandle(handle)


def listener_owner(port: int) -> int | None:
    """MIB_TCPROW_OWNER_PID, apenas listeners IPv4 no endereço local solicitado."""
    table = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    table.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.BOOL,
        wintypes.ULONG,
        wintypes.DWORD,
        wintypes.ULONG,
    ]
    size = wintypes.DWORD()
    for _ in range(4):
        data = ctypes.create_string_buffer(size.value) if size.value else None
        result = table(data, ctypes.byref(size), False, socket.AF_INET, 3, 0)
        if result == 122:  # ERROR_INSUFFICIENT_BUFFER; a tabela pode crescer entre consultas
            continue
        if result or data is None:
            raise OSError("Não foi possível verificar a porta local.")
        (count,) = struct.unpack_from("<I", data)
        for index in range(count):
            _, addr, local_port, _, _, pid = struct.unpack_from("<IIIIII", data, 4 + index * 24)
            if addr == 0x0100007F and socket.ntohs(local_port & 0xFFFF) == port:
                return int(pid)
        return None
    raise OSError("Não foi possível verificar a porta local.")
