"""Janela do inicializador CEI para o Windows."""

import queue
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

CODE = Path(__file__).absolute().parents[1]
sys.path[:0] = [str(CODE / "src"), str(CODE)]

from scripts.desktop_runtime import ChromeApp, DesktopConfig, Session, desktop_config  # noqa: E402
from scripts.desktop_windows import WindowSignal  # noqa: E402

STATES = {
    "starting": ("Iniciando", "Preparando o servidor e verificando o painel."),
    "running": ("Em execução", "Você pode fechar o Chrome e voltar ao CEI por esta janela."),
    "stopping": ("Encerrando", "Aguardando a conclusão das operações locais."),
    "waiting": ("Encerrando", "O servidor precisa de mais tempo para concluir. Aguarde."),
    "closing_browser": ("Encerrando", "Servidor encerrado. Fechando a janela do CEI."),
    "stopped": ("Encerrado", "O servidor foi encerrado. Você pode iniciar outra sessão."),
    "occupied": (
        "Erro",
        "A porta {port} está em uso. Encerre a outra sessão somente se a reconhecer.",
    ),
    "unready": ("Erro", "O painel não confirmou a prontidão. Tente iniciar novamente."),
    "lost": ("Erro", "O servidor foi interrompido. Você pode iniciar uma nova sessão."),
    "failed": ("Erro", "Falha ao iniciar ou manter o servidor. Consulte o registro local."),
    "panel_busy": (
        "Painel indisponível",
        "O servidor continua ativo. Aguarde um momento e use Abrir CEI.",
    ),
    "browser_error": (
        "Erro ao abrir o Chrome",
        "O servidor está ativo. Confira o Chrome e feche janelas extras do CEI antes de tentar novamente.",
    ),
    "browser_close_error": (
        "Servidor encerrado",
        "O fechamento da janela do CEI não foi confirmado. Se ela continuar aberta, feche-a manualmente.",
    ),
}
BUSY = {"stopping", "waiting", "closing_browser"}
ACTIVE = {"running", "panel_busy", "browser_error"}
BG, CARD, TEXT, MUTED, INDIGO = "#11172a", "#1b243d", "#f4f6ff", "#bdc8e4", "#4957b7"


class Launcher:
    def __init__(self, root: tk.Tk, config: DesktopConfig, signal: WindowSignal) -> None:
        self.root, self.config, self.signal = root, config, signal
        self.events: queue.Queue[str] = queue.Queue()
        self.chrome = ChromeApp()
        self.session: Session | None = None
        self.close_when_done = False
        self.state = "starting"
        personal = config.origin == "REAL_USE"
        root.title(
            "CEI · Mesa de Estudos" if personal else "CEI · Mesa de Estudos — Prévia sintética"
        )
        root.configure(bg=BG)
        root.resizable(True, True)
        root.protocol("WM_DELETE_WINDOW", self.close)
        assets = CODE / "scripts" / "marca"
        root.tk.call("wm", "iconbitmap", str(root), "-default", str(assets / "CEI.ico"))
        self.logo = tk.PhotoImage(master=root, file=assets / "cei-icon-512.png").subsample(8)
        frame = tk.Frame(root, bg=BG, padx=24, pady=22)
        frame.pack(fill="both", expand=True)
        head = tk.Frame(frame, bg=BG)
        head.pack(fill="x")
        tk.Label(head, image=self.logo, bg=BG).pack(side="left", padx=(0, 14))
        tk.Label(head, text="Mesa de Estudos", bg=BG, fg=TEXT, font=("Segoe UI", 19, "bold")).pack(
            anchor="w"
        )
        tk.Label(
            head,
            text="CEI  ·  Uso pessoal" if personal else "CEI  ·  Prévia sintética",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w")
        card = tk.Frame(frame, bg=CARD, padx=16, pady=12)
        card.pack(fill="both", expand=True, pady=(18, 14))
        self.title = tk.Label(card, anchor="w", bg=CARD, fg=TEXT, font=("Segoe UI", 14, "bold"))
        self.title.pack(fill="x")
        self.detail = tk.Label(
            card,
            anchor="w",
            justify="left",
            wraplength=390,
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 10),
        )
        self.detail.pack(fill="x", pady=(4, 0))
        card.bind(
            "<Configure>",
            lambda event: self.detail.configure(wraplength=max(100, event.width - 38)),
        )
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            "Mesa.TButton",
            font=("Segoe UI", 10),
            foreground=TEXT,
            background=CARD,
            padding=(12, 8),
            focuscolor=TEXT,
            bordercolor=MUTED,
        )
        style.configure("Primary.Mesa.TButton", background=INDIGO)
        for name in ("Mesa.TButton", "Primary.Mesa.TButton"):
            style.map(
                name,
                background=[("disabled", CARD), ("active", "#384777")],
                foreground=[("disabled", "#96a1bc")],
            )
        actions = tk.Frame(frame, bg=BG)
        actions.pack(fill="x")
        self.open_button = ttk.Button(
            actions, text="Abrir CEI", style="Primary.Mesa.TButton", command=self.open
        )
        self.open_button.pack(side="left")
        self.stop_button = ttk.Button(
            actions, text="Encerrar aplicativo", style="Mesa.TButton", command=self.close
        )
        self.stop_button.pack(side="right")
        self.start()
        root.update_idletasks()
        root.minsize(max(460, frame.winfo_reqwidth()), max(270, frame.winfo_reqheight() + 16))
        root.after(100, self.tick)

    def start(self) -> None:
        self.close_when_done = False
        self.session = Session(self.config, self.events.put, self.chrome.open, self.chrome.close)
        self.render("starting")
        threading.Thread(target=self.session.run, name="Supervisor CEI", daemon=True).start()

    def render(self, state: str) -> None:
        self.state = state
        title, detail = STATES[state]
        self.title.configure(text=title)
        self.detail.configure(text=detail.format(port=self.config.port))
        final = state not in ACTIVE | BUSY | {"starting"}
        self.open_button.configure(
            text="Iniciar CEI" if final else "Abrir CEI",
            state="normal" if state in ACTIVE or final else "disabled",
        )
        self.stop_button.configure(
            text="Fechar" if final else "Encerrar aplicativo",
            state="disabled" if state in BUSY else "normal",
        )

    def open(self) -> None:
        if self.session is None:
            self.start()
        elif self.state in ACTIVE:
            self.session.reopen.set()

    def close(self) -> None:
        if self.session is None:
            self.root.destroy()
        elif self.state in BUSY:
            self.close_when_done = True
        elif messagebox.askyesno(
            "Encerrar o CEI?",
            "Deseja encerrar o servidor e fechar a janela do CEI no Chrome e o inicializador?",
            parent=self.root,
            default="no",
        ):
            self.close_when_done = True
            self.render("stopping")
            self.session.stop.set()

    def tick(self) -> None:
        if self.signal.requested():
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        while not self.events.empty():
            state = self.events.get_nowait()
            from shared.infrastructure.local_boundary import admit

            try:
                journal = admit(self.config.control / "inicializador.log", require_existing=False)
                with journal.open("a", encoding="utf-8") as stream:
                    stream.write(f"{datetime.now().isoformat(timespec='seconds')} {state}\n")
            except (ValueError, OSError):
                pass  # Falha de diagnóstico não deve interromper a supervisão.
            if self.close_when_done and state in ACTIVE | {"starting"}:
                continue
            self.render(state)
            if state not in ACTIVE | BUSY | {"starting"}:
                self.session = None
                if self.close_when_done and state == "stopped":
                    self.open_button.configure(state="disabled")
                    self.stop_button.configure(state="disabled")
                    self.root.after(650, self.root.destroy)
                    return
        self.root.after(120, self.tick)


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        config = desktop_config()
        signal = WindowSignal(config.control)
    except (OSError, ValueError, KeyError, TypeError):
        messagebox.showerror(
            "CEI · Erro",
            "Esta instalação não pôde ser iniciada. Confira o atalho, a integridade e a autorização local.",
            parent=root,
        )
        root.destroy()
        return
    try:
        if signal.first:
            Launcher(root, config, signal)
            root.deiconify()
            root.mainloop()
    except (OSError, tk.TclError):
        messagebox.showerror(
            "CEI · Erro",
            "Não foi possível abrir a janela. Confira os arquivos do inicializador.",
            parent=root,
        )
    finally:
        signal.close()


if __name__ == "__main__":
    main()
