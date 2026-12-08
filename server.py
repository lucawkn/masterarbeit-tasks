"""Masterarbeit-Tasks: kleiner lokaler Server + App-Fenster.

Start:  Verknüpfung "Masterarbeit Tasks" (Startmenü/Desktop) oder "Starten.bat"
        Eigenes Fenster via pywebview (.venv); Fenster schließen = App beenden.
        Verknüpfungen neu anlegen: Verknuepfungen-erstellen.ps1
Daten:  tasks.json im Datenordner. Standard: data/ im App-Ordner.
        Für Sync zwischen Geräten in config.json z. B. eintragen:
            {"data_dir": "C:/Users/<name>/OneDrive/Masterarbeit-Tasks"}
        Sicherungen bleiben lokal pro Gerät in data/backups/.
Sync:   Beim Speichern wird pro Task zusammengeführt (neuere Änderung gewinnt),
        gelöschte Tasks werden in "deleted" vermerkt, damit sie nicht zurückkommen.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_ID = "masterarbeit-tasks"
APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
LOCAL_DIR = Path(os.environ.get("MT_LOCAL_DIR", APP_DIR / "data"))   # nur dieses Gerät
CONFIG_FILE = APP_DIR / "config.json"


def _data_dir() -> Path:
    if os.environ.get("MT_DATA_DIR"):                     # zum Testen
        return Path(os.environ["MT_DATA_DIR"])
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if cfg.get("data_dir"):
            return Path(os.path.expandvars(os.path.expanduser(cfg["data_dir"])))
    except FileNotFoundError:
        pass
    return LOCAL_DIR


DATA_DIR = _data_dir()
DATA_FILE = DATA_DIR / "tasks.json"
BACKUP_DIR = LOCAL_DIR / "backups"
LOG_FILE = LOCAL_DIR / "server.log"
HOST = "127.0.0.1"
_FIRST_PORT = int(os.environ.get("MT_PORT", 8765))
PORTS = range(_FIRST_PORT, _FIRST_PORT + 11)
KEEP_BACKUPS = 60

_lock = threading.Lock()


def log(msg: str) -> None:
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg.rstrip() + "\n")


def _retry(fn, tries: int = 8, wait: float = 0.25):
    """Sync-Programme (OneDrive & Co.) sperren Dateien manchmal kurz."""
    for i in range(tries):
        try:
            return fn()
        except (PermissionError, json.JSONDecodeError):
            if i == tries - 1:
                raise
            time.sleep(wait)


def load_data() -> dict:
    if not DATA_FILE.exists():
        return {"version": 1, "tasks": [], "deleted": {}}

    def read():
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    data = _retry(read)
    data.setdefault("tasks", [])
    data.setdefault("deleted", {})
    return data


def merge(base: dict, incoming: dict) -> dict:
    """Stand auf der Platte (base) mit dem Stand der App (incoming) zusammenführen."""
    deleted = dict(base.get("deleted") or {})
    for tid, ts in (incoming.get("deleted") or {}).items():
        if ts > deleted.get(tid, ""):
            deleted[tid] = ts
    by_id = {t["id"]: t for t in base.get("tasks", []) if "id" in t}
    order = [t["id"] for t in incoming.get("tasks", []) if "id" in t]
    for t in incoming.get("tasks", []):
        if "id" not in t:
            continue
        cur = by_id.get(t["id"])
        if cur is None or t.get("updatedAt", "") >= cur.get("updatedAt", ""):
            by_id[t["id"]] = t
    order += [tid for tid in by_id if tid not in set(order)]
    tasks = [by_id[tid] for tid in order
             if not (tid in deleted and deleted[tid] >= by_id[tid].get("updatedAt", ""))]
    out = {**base, **{k: v for k, v in incoming.items() if k not in ("tasks", "deleted")}}
    out["tasks"] = tasks
    out["deleted"] = deleted
    return out


def migrate_local_data() -> None:
    """Beim ersten Start mit neuem Datenordner die bisherigen lokalen Tasks mitnehmen."""
    local_file = LOCAL_DIR / "tasks.json"
    if DATA_DIR.resolve() == LOCAL_DIR.resolve() or not local_file.exists():
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        local = json.loads(local_file.read_text(encoding="utf-8"))
        save_data(merge(load_data(), local))
    local_file.rename(local_file.with_name(f"tasks-umgezogen-{date.today().isoformat()}.json"))
    log(f"Lokale Tasks nach {DATA_DIR} übernommen.")


def backup_today() -> None:
    """Vor der ersten Änderung des Tages den alten Stand sichern."""
    if not DATA_FILE.exists():
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"tasks-{date.today().isoformat()}.json"
    if not target.exists():
        shutil.copy2(DATA_FILE, target)
        backups = sorted(BACKUP_DIR.glob("tasks-*.json"))
        for old in backups[:-KEEP_BACKUPS]:
            old.unlink(missing_ok=True)


def save_data(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    backup_today()
    tmp = DATA_FILE.with_name(f".tasks-{socket.gethostname()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    _retry(lambda: os.replace(tmp, DATA_FILE))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keine Konsolen-Ausgabe
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            body = (STATIC_DIR / "index.html").read_bytes()
            self._send(200, body, "text/html; charset=utf-8")
        elif path in ("/app.png", "/favicon.ico"):
            name = "app.png" if path == "/app.png" else "app.ico"
            ctype = "image/png" if name.endswith(".png") else "image/x-icon"
            self._send(200, (STATIC_DIR / name).read_bytes(), ctype)
        elif path == "/api/focus":
            threading.Thread(target=focus_window, daemon=True).start()
            self._json(200, {"ok": True})
        elif path == "/api/health":
            self._json(200, {"app": APP_ID})
        elif path == "/api/data":
            with _lock:
                self._json(200, load_data())
        else:
            self._json(404, {"error": "not found"})

    def do_PUT(self):
        if self.path.split("?")[0] != "/api/data":
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
                raise ValueError("ungültiges Format")
            with _lock:
                merged = merge(load_data(), data)
                save_data(merged)
            self._json(200, {"ok": True, "data": merged})
        except Exception as e:  # noqa: BLE001
            log(traceback.format_exc())
            self._json(400, {"error": str(e)})


def running_instance(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/api/health", timeout=1) as r:
            return json.load(r).get("app") == APP_ID
    except Exception:  # noqa: BLE001
        return False


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((HOST, port)) != 0


def open_window(url: str) -> None:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for exe in candidates:
        if os.path.exists(exe):
            subprocess.Popen([exe, f"--app={url}", "--window-size=1100,850"])
            return
    webbrowser.open(url)


APP_USER_MODEL_ID = "MasterarbeitTasks.App"   # verbindet Fenster + Taskleisten-Verknüpfung
ICON_FILE = STATIC_DIR / "app.ico"
_window = None


def focus_window() -> None:
    """Bereits offenes App-Fenster nach vorne holen (zweiter Klick auf das Symbol)."""
    if _window is None:
        return
    try:
        _window.restore()
        _window.show()
        _window.on_top = True
        _window.on_top = False
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())


def _style_native_window() -> None:
    """Dunkle Titelleiste + eigenes Symbol (Windows / WinForms)."""
    try:
        import ctypes
        form = _window.native
        hwnd = form.Handle.ToInt32()
        val = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (neu / alt)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), 4) == 0:
                break
        import clr  # noqa: F401  (pythonnet, kommt mit pywebview)
        from System.Drawing import Icon  # type: ignore
        from System import Action  # type: ignore

        def apply():
            form.Icon = Icon(str(ICON_FILE))
            # Fenster kurz neu zeichnen, damit die dunkle Titelleiste sofort greift
            w = form.Width
            form.Width = w + 1
            form.Width = w
        form.Invoke(Action(apply))
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())


def run_app_window(url: str) -> bool:
    """Eigenes Programmfenster (pywebview). False, wenn pywebview fehlt."""
    try:
        import webview
    except ImportError:
        return False
    global _window
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:  # noqa: BLE001
        pass
    _window = webview.create_window(
        "Masterarbeit · Tasks", url, width=1100, height=850, min_size=(420, 500),
        background_color="#13161b",
    )
    _window.events.shown += _style_native_window
    webview.start(icon=str(ICON_FILE))
    return True


def main() -> None:
    for port in PORTS:
        url = f"http://{HOST}:{port}/"
        if running_instance(port):          # App läuft schon -> Fenster nach vorne holen
            try:
                urllib.request.urlopen(f"http://{HOST}:{port}/api/focus", timeout=2).read()
            except Exception:  # noqa: BLE001  (alte Version ohne /api/focus)
                open_window(url)
            return
        if port_free(port):
            try:
                migrate_local_data()
            except Exception:  # noqa: BLE001
                log(traceback.format_exc())
            server = ThreadingHTTPServer((HOST, port), Handler)
            if "--no-window" in sys.argv:
                server.serve_forever()
                return
            threading.Thread(target=server.serve_forever, daemon=True).start()
            if not run_app_window(url):      # Fallback: Edge-App-Fenster, Server läuft weiter
                open_window(url)
                threading.Event().wait()
            server.shutdown()                # Fenster geschlossen -> App beendet
            return
    log("Kein freier Port gefunden.")


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())
        raise
