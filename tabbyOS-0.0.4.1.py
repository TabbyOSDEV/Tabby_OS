import code
import contextlib
import hashlib
import getpass
import io
import json
import os
import platform
import secrets
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText


def _memory_summary():
    """Return installed memory when the platform exposes it."""
    try:
        if platform.system() == "Windows":
            import ctypes

            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("length", ctypes.c_ulong), ("memory_load", ctypes.c_ulong),
                    ("total_phys", ctypes.c_ulonglong), ("avail_phys", ctypes.c_ulonglong),
                    ("total_page_file", ctypes.c_ulonglong), ("avail_page_file", ctypes.c_ulonglong),
                    ("total_virtual", ctypes.c_ulonglong), ("avail_virtual", ctypes.c_ulonglong),
                    ("avail_extended_virtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.length = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return (f"{status.total_phys / (1024 ** 3):.1f} GiB total, "
                        f"{status.avail_phys / (1024 ** 3):.1f} GiB available")
        elif hasattr(os, "sysconf"):
            total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
            return f"{total / (1024 ** 3):.1f} GiB total"
    except (AttributeError, OSError, ValueError):
        pass
    return "Unavailable"


def show_sysinf():
    logo = "\n".join([
        "      /\\            /\\",
        "     /  \\__________/  \\",
        "    /                  \\",
        "   /      |          |  \\",
        "  |    ___|       ___|   |",
        "  |                      |",
        "   \\        \\__/        /",
        "    \\                  /",
        "     \\________________/",
    ])
    user = getpass.getuser()
    host = platform.node() or "TabbyOS"
    cpu = platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "Unknown")
    info = [
        f"{user}@{host}",
        "-" * max(18, len(user) + len(host) + 1),
        f"OS       : TabbyOS 0.0.3",
        f"Host     : {host}",
        f"CPU      : {cpu}",
        f"Cores    : {os.cpu_count() or 'Unknown'}",
        f"Memory   : {_memory_summary()}",
        f"Python   : {platform.python_version()}",
    ]
    logo_lines = logo.splitlines()
    width = max(map(len, logo_lines), default=0)
    for index in range(max(len(logo_lines), len(info))):
        left = logo_lines[index] if index < len(logo_lines) else ""
        right = info[index] if index < len(info) else ""
        print(f"{left:<{width}}  {right}")


class MiniTerminalApp:
    def __init__(self, root):
        self.root = root
        self.root.title("TabbyOS Desktop v0.1")
        self.root.geometry("1280x720")
        self.root.minsize(720, 480)
        self.profile_path = Path.home() / ".tabbyos" / "profile.json"
        self.username = ""
        self.terminal_window = None

        self.container = tk.Frame(root, bg="#142437")
        self.container.pack(fill="both", expand=True)
        self.show_login()

    def clear_screen(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    def _load_profile(self):
        try:
            return json.loads(self.profile_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def _save_profile(self, username, password):
        profile = {"username": username, "salt": "", "password_hash": ""}
        if password:
            salt = secrets.token_hex(16)
            digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                         salt.encode("ascii"), 200_000).hex()
            profile.update(salt=salt, password_hash=digest)
        self.profile_path.parent.mkdir(parents=True, exist_ok=True)
        self.profile_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")

    def show_login(self):
        self.clear_screen()
        first_boot = self._load_profile() is None
        card = tk.Frame(self.container, bg="#20364d", padx=36, pady=30)
        card.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(card, text="TabbyOS", bg="#20364d", fg="#f2f5f8",
                 font=("Segoe UI", 28, "bold")).pack(pady=(0, 4))
        tk.Label(card, text="Create your user" if first_boot else "Welcome back",
                 bg="#20364d", fg="#bdc9d5", font=("Segoe UI", 12)).pack(pady=(0, 20))

        tk.Label(card, text="Username", bg="#20364d", fg="#f2f5f8").pack(anchor="w")
        username_entry = tk.Entry(card, font=("Segoe UI", 12), width=30)
        username_entry.pack(pady=(4, 12), ipady=5)
        tk.Label(card, text="Password (optional)" if first_boot else "Password (if set)",
                 bg="#20364d", fg="#f2f5f8").pack(anchor="w")
        password_entry = tk.Entry(card, font=("Segoe UI", 12), width=30, show="•")
        password_entry.pack(pady=(4, 10), ipady=5)
        message = tk.Label(card, text="", bg="#20364d", fg="#ffb4a9")
        message.pack(pady=(0, 8))

        def submit(event=None):
            username = username_entry.get().strip()
            password = password_entry.get()
            if not username:
                message.config(text="Enter a username to continue.")
                return
            profile = self._load_profile()
            if profile is None:
                try:
                    self._save_profile(username, password)
                except OSError as exc:
                    message.config(text=f"Could not save user profile: {exc}")
                    return
            else:
                if username != profile.get("username"):
                    message.config(text="That username was not found.")
                    return
                expected = profile.get("password_hash", "")
                if expected:
                    actual = hashlib.pbkdf2_hmac(
                        "sha256", password.encode("utf-8"),
                        profile.get("salt", "").encode("ascii"), 200_000).hex()
                    if not secrets.compare_digest(actual, expected):
                        message.config(text="Incorrect password.")
                        return
            self.username = username
            self.show_desktop()

        tk.Button(card, text="Continue", command=submit, width=24,
                  bg="#63b9a5", fg="#10212d", relief="flat",
                  font=("Segoe UI", 11, "bold")).pack(ipady=7, pady=(5, 0))
        username_entry.bind("<Return>", submit)
        password_entry.bind("<Return>", submit)
        username_entry.focus_set()

    def show_desktop(self):
        self.clear_screen()
        topbar = tk.Frame(self.container, bg="#0e1c2a", height=42)
        topbar.pack(fill="x")
        tk.Label(topbar, text="  TabbyOS", bg="#0e1c2a", fg="#f2f5f8",
                 font=("Segoe UI", 12, "bold")).pack(side="left", pady=9)
        tk.Label(topbar, text=f"User: {self.username}  ", bg="#0e1c2a",
                 fg="#bdc9d5", font=("Segoe UI", 10)).pack(side="right", pady=10)

        icons = tk.Frame(self.container, bg="#142437")
        icons.place(relx=0.5, rely=0.46, anchor="center")
        self._desktop_icon(icons, "▣", "TabbyTerm", self.show_python_terminal, 0)
        self._desktop_icon(icons, "⏻", "Shutdown/Exit", self.root.destroy, 1)

        bottom = tk.Label(self.container, text="TabbyOS Python Desktop",
                          bg="#142437", fg="#8fa5ba", font=("Segoe UI", 9))
        bottom.pack(side="bottom", pady=12)

    def _desktop_icon(self, parent, symbol, label, command, column):
        button = tk.Button(parent, text=f"{symbol}\n\n{label}", command=command,
                           bg="#20364d", fg="#f2f5f8", activebackground="#2b4965",
                           activeforeground="#ffffff", relief="flat", width=18,
                           height=6, font=("Segoe UI", 11))
        button.grid(row=0, column=column, padx=18)

    def show_python_terminal(self):
        if self.terminal_window is not None and self.terminal_window.winfo_exists():
            self.terminal_window.lift()
            self.terminal_window.focus_force()
            return

        self.terminal_window = tk.Toplevel(self.root)
        self.terminal_window.title("TabbyTerm — TabbyOS")
        self.terminal_window.geometry("900x560")
        self.terminal_window.minsize(600, 380)
        self.terminal_window.configure(bg="#101418")
        self.terminal_window.protocol("WM_DELETE_WINDOW", self.close_terminal)

        top = ttk.Frame(self.terminal_window, padding=(10, 8))
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(
            top, text="TabbyTerm",
            font=("Segoe UI", 16, "bold")
        ).pack(side="left")
        ttk.Button(
            top, text="Close", command=self.close_terminal
        ).pack(side="right")

        # The terminal itself is editable: click inside and type after >>>.
        self.terminal = ScrolledText(
            self.terminal_window, bg="#101418", fg="#d8e2dc",
            insertbackground="white", font=("Consolas", 11),
            wrap="word", padx=10, pady=10,
            undo=False
        )
        self.terminal.pack(fill="both", expand=True)
        self.terminal.bind("<Return>", self.on_enter)
        self.terminal.bind("<BackSpace>", self.protect_prompt)
        self.terminal.bind("<Home>", self.on_home)
        self.terminal.bind("<KeyPress>", self.keep_cursor_at_end)

        self.interpreter = code.InteractiveConsole(
            locals={"__name__": "__main__"}
        )
        self.more_input = False
        self.prompt_start = "1.0"

        self.terminal.insert(
            "end",
            "Python interactive interpreter\n"
            "Click after the >>> prompt and type Python code.\n"
            "Press Enter to run. Type :menu or click Close to return to the desktop.\n\n"
        )
        self.add_prompt()
        self.terminal.focus_set()

    def close_terminal(self):
        if self.terminal_window is not None and self.terminal_window.winfo_exists():
            self.terminal_window.destroy()
        self.terminal_window = None

    def add_prompt(self):
        prompt = "... " if self.more_input else ">>> "
        self.terminal.insert("end", prompt)
        self.prompt_start = self.terminal.index("end-1c")
        self.terminal.mark_set("insert", "end-1c")
        self.terminal.see("end")

    def keep_cursor_at_end(self, event):
        # Keep typing in the active command line, not in previous output.
        if event.keysym in ("Left", "Up", "Prior", "Home"):
            if self.terminal.compare("insert", "<", self.prompt_start):
                self.terminal.mark_set("insert", "end-1c")
        return None

    def protect_prompt(self, event):
        if self.terminal.compare("insert", "<=", self.prompt_start):
            return "break"
        return None

    def on_home(self, event):
        self.terminal.mark_set("insert", self.prompt_start)
        return "break"

    def on_enter(self, event):
        line = self.terminal.get(self.prompt_start, "end-1c")
        self.terminal.insert("end", "\n")

        if line.strip() == "sysinf":
            try:
                sysinf_output = io.StringIO()
                with contextlib.redirect_stdout(sysinf_output):
                    show_sysinf()
                self.terminal.insert("end", sysinf_output.getvalue())
            except Exception as exc:
                self.terminal.insert("end", f"Could not read system information: {exc}\n")
            self.add_prompt()
            return "break"

        if line.strip() == ":menu":
            self.close_terminal()
            return "break"

        stdout_buffer = io.StringIO()
        stderr_buffer = io.StringIO()

        try:
            with contextlib.redirect_stdout(stdout_buffer), \
                 contextlib.redirect_stderr(stderr_buffer):
                self.more_input = self.interpreter.push(line)
        except SystemExit:
            self.terminal.insert("end", "Python requested to exit.\n")
            self.more_input = False
        except Exception as exc:
            self.terminal.insert("end", f"{type(exc).__name__}: {exc}\n")
            self.more_input = False

        output = stdout_buffer.getvalue()
        errors = stderr_buffer.getvalue()
        if output:
            self.terminal.insert("end", output)
            if not output.endswith("\n"):
                self.terminal.insert("end", "\n")
        if errors:
            self.terminal.insert("end", errors)
            if not errors.endswith("\n"):
                self.terminal.insert("end", "\n")

        self.add_prompt()
        return "break"


if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("clam")
    except tk.TclError:
        pass
    MiniTerminalApp(root)
    root.mainloop()
