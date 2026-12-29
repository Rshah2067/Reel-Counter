"""Colours by role, light and dark, following the system setting."""
import subprocess, sys
from tkinter import font, ttk

LIGHT = dict(surface="#f4f5f6", table="#ffffff", line="#c9cdd2", text="#1b1e22", muted="#5a626b", accent="#1a5fb4", on_accent="#ffffff",
             ok="#1d6b2f", warn="#8a5300", error="#b3261e", field="#ffffff", hover="#e4e7ea")
DARK = dict(surface="#202327", table="#17191c", line="#3c4147", text="#e6e8ea", muted="#a0a8b1", accent="#4a8fe0", on_accent="#0b0d10",
            ok="#7ccf8a", warn="#e8b04b", error="#ff8a80", field="#17191c", hover="#2d3136")


def system_dark():
    try:
        if sys.platform == "win32":
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        cmd = ["defaults", "read", "-g", "AppleInterfaceStyle"] if sys.platform == "darwin" else ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"]
        return "dark" in subprocess.run(cmd, capture_output=True, text=True, timeout=2).stdout.lower()
    except Exception:
        return False


def pick(root, names):
    have = set(font.families(root))
    return next((n for n in names if n in have), None)


def fonts(root):
    ui = pick(root, ["Atkinson Hyperlegible Next", "Atkinson Hyperlegible", "Verdana", "DejaVu Sans"]) or "TkDefaultFont"
    mono = pick(root, ["Atkinson Hyperlegible Mono", "DejaVu Sans Mono", "Consolas", "Menlo"]) or "TkFixedFont"
    return dict(ui=(ui, 10), small=(ui, 9), mono=(mono, 10), big=(mono, 22, "bold"))


def apply(root, c, f):
    s = ttk.Style(root)
    s.theme_use("clam")
    root.configure(bg=c["surface"])
    s.configure(".", background=c["surface"], foreground=c["text"], font=f["ui"], bordercolor=c["line"], lightcolor=c["surface"], darkcolor=c["surface"],
                troughcolor=c["surface"], fieldbackground=c["field"], insertcolor=c["text"], arrowcolor=c["text"], focuscolor=c["accent"])
    s.configure("Muted.TLabel", foreground=c["muted"], font=f["small"])
    s.configure("Mono.TLabel", font=f["mono"])
    s.configure("Big.TLabel", font=f["big"])
    for n in ("ok", "warn", "error"):
        s.configure(n + ".TLabel", foreground=c[n])
        s.configure(n + ".Big.TLabel", foreground=c[n], font=f["big"])
    s.configure("TButton", padding=(8, 2), relief="flat", borderwidth=1, background=c["hover"])
    s.map("TButton", background=[("disabled", c["surface"]), ("active", c["line"])], foreground=[("disabled", c["muted"])])
    s.configure("Main.TButton", background=c["accent"], foreground=c["on_accent"])
    s.map("Main.TButton", background=[("disabled", c["surface"]), ("active", c["accent"])], foreground=[("disabled", c["muted"])])
    s.configure("TEntry", padding=(4, 2))
    s.map("TEntry", bordercolor=[("focus", c["accent"])])
    s.configure("Treeview", background=c["table"], fieldbackground=c["table"], foreground=c["text"], rowheight=24, font=f["mono"], borderwidth=0)
    s.map("Treeview", background=[("selected", c["accent"])], foreground=[("selected", c["on_accent"])])
    s.configure("Treeview.Heading", background=c["surface"], foreground=c["text"], font=f["small"], relief="flat", padding=(4, 3))
    s.map("Treeview.Heading", background=[("active", c["hover"])])
    s.configure("TSeparator", background=c["line"])
    for n in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        s.configure(n, background=c["hover"])
        s.map(n, background=[("disabled", c["surface"]), ("active", c["line"])], arrowcolor=[("disabled", c["muted"])])


def menu_colours(c, f):
    return dict(bg=c["surface"], fg=c["text"], activebackground=c["accent"], activeforeground=c["on_accent"], selectcolor=c["text"],
                disabledforeground=c["muted"], borderwidth=1, relief="flat", tearoff=0, font=f["ui"])
