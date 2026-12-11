"""
Smart PC Software Updater & Manager
====================================
DEVELOP BY: SHAWN CHOWDHURY
WWW.SOFTKEYBAZAR.COM | WWW.SCITBOSS.COM | WWW.CRACKYBAY.COM

Requirements: Python 3.10+, Windows 10/11

"""

import os
import sys
import json
import time
import re
import csv
import subprocess
import threading
import queue
import logging
import winreg
import ctypes
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, List, Tuple
import tkinter as tk
from tkinter import ttk, messagebox

# ============================================================
# CONSTANTS
# ============================================================
APP_NAME = "Patch My PC - Home Updater"
APP_VERSION = "5.0.0.0"
APP_ID = "SmartPCUpdater"
DEVELOPER = "SHAWN CHOWDHURY"
WEBSITES = ["WWW.SOFTKEYBAZAR.COM", "WWW.SCITBOSS.COM", "WWW.CRACKYBAY.COM"]

CONFIG_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_ID
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.json"
EXCLUDED_FILE = CONFIG_DIR / "excluded.json"
LOG_FILE = CONFIG_DIR / "app.log"

# ============================================================
# THEMES
# ============================================================
THEMES = {
    "dark": {
        "bg": "#0f1117", "sidebar_bg": "#0a0c10",
        "card_bg": "#1a1d24", "card_hover": "#21252e",
        "card_border": "#2a2f3a", "text": "#e8eaed",
        "text_muted": "#8b92a0", "text_dim": "#5a6070",
        "accent": "#22c55e", "accent_hover": "#16a34a",
        "danger": "#ef4444", "danger_dim": "#3a1e1e",
        "warning": "#f59e0b", "warning_dim": "#3a2e1e",
        "info": "#3b82f6", "purple": "#8b5cf6",
        "border": "#1e222b", "divider": "#1a1e26",
        "white": "#ffffff", "black": "#000000",
        "header_bg": "#0f1117", "input_bg": "#1a1d24",
        "scrollbar": "#2a2f3a", "scrollbar_hover": "#3a404e",
        "progress_bg": "#1a1d24",
        "badge_green_bg": "#1e3a2a", "badge_green_fg": "#22c55e",
        "badge_red_bg": "#3a1e1e", "badge_red_fg": "#ef4444",
        "badge_yellow_bg": "#3a2e1e", "badge_yellow_fg": "#f59e0b",
    },
    "light": {
        "bg": "#f5f6fa", "sidebar_bg": "#ffffff",
        "card_bg": "#ffffff", "card_hover": "#f8f9fc",
        "card_border": "#e2e5ec", "text": "#1a1d24",
        "text_muted": "#6b7280", "text_dim": "#9ca3af",
        "accent": "#16a34a", "accent_hover": "#15803d",
        "danger": "#dc2626", "danger_dim": "#fee2e2",
        "warning": "#d97706", "warning_dim": "#fef3c7",
        "info": "#2563eb", "purple": "#7c3aed",
        "border": "#e2e5ec", "divider": "#eef0f4",
        "white": "#ffffff", "black": "#000000",
        "header_bg": "#ffffff", "input_bg": "#f8f9fc",
        "scrollbar": "#d1d5db", "scrollbar_hover": "#9ca3af",
        "progress_bg": "#e5e7eb",
        "badge_green_bg": "#dcfce7", "badge_green_fg": "#16a34a",
        "badge_red_bg": "#fee2e2", "badge_red_fg": "#dc2626",
        "badge_yellow_bg": "#fef3c7", "badge_yellow_fg": "#d97706",
    }
}

# ============================================================
# LOGGING
# ============================================================
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(APP_ID)


# ============================================================
# UTILITIES
# ============================================================
def is_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def run_command(cmd, timeout=120, shell=False):
    try:
        si = None
        if sys.platform == "win32":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = subprocess.SW_HIDE

        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            shell=shell, startupinfo=si, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except FileNotFoundError:
        return -2, "", "Command not found"
    except Exception as e:
        return -3, "", str(e)


def parse_version(v):
    if not v:
        return (0,)
    v = re.sub(r"[^\d.]", "", v)
    parts = []
    for p in v.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    return tuple(parts) if parts else (0,)


def version_compare(v1, v2):
    t1, t2 = parse_version(v1), parse_version(v2)
    m = max(len(t1), len(t2))
    t1 += (0,) * (m - len(t1))
    t2 += (0,) * (m - len(t2))
    return -1 if t1 < t2 else (1 if t1 > t2 else 0)


def format_date(d):
    if not d:
        return "—"
    try:
        if len(d) == 8 and d.isdigit():
            return datetime.strptime(d, "%Y%m%d").strftime("%d-%b-%Y")
        return datetime.fromisoformat(d.replace("Z", "+00:00")).strftime("%d-%b-%Y")
    except Exception:
        return d


# ============================================================
# CONFIG MANAGER
# ============================================================
class ConfigManager:
    DEFAULT = {
        "theme": "dark", "start_with_windows": False,
        "minimize_on_startup": False, "minimize_to_tray": True,
        "enable_background_scanning": True, "scan_interval_hours": 6,
        "enable_notifications": True, "download_after_approval": True,
        "ask_before_install": True, "create_restore_point": False,
        "check_updates_on_startup": True,
        "last_scan_time": None, "next_scan_time": None,
        "window_geometry": "1280x760",
        "cache_path": str(CONFIG_DIR / "cache"),
        "portable_path": str(CONFIG_DIR / "portable"),
    }

    def __init__(self):
        self.config = dict(self.DEFAULT)
        self.load()

    def load(self):
        try:
            if CONFIG_FILE.exists():
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self.config.update(json.load(f))
        except Exception as e:
            log.error(f"Config load: {e}")

    def save(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            log.error(f"Config save: {e}")

    def get(self, k, d=None):
        return self.config.get(k, d)

    def set(self, k, v):
        self.config[k] = v
        self.save()


# ============================================================
# HISTORY MANAGER
# ============================================================
class HistoryManager:
    def __init__(self):
        self.history = []
        self.load()

    def load(self):
        try:
            if HISTORY_FILE.exists():
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    self.history = json.load(f)
        except Exception as e:
            log.error(f"History load: {e}")

    def save(self):
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.history, f, indent=2)
        except Exception as e:
            log.error(f"History save: {e}")

    def add(self, entry):
        entry["timestamp"] = datetime.now().isoformat()
        self.history.insert(0, entry)
        self.history = self.history[:1000]
        self.save()

    def export_csv(self, path):
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Date", "Software", "Previous", "New", "Source", "Result", "Error"])
                for h in self.history:
                    w.writerow([h.get("timestamp", ""), h.get("software_name", ""),
                                h.get("old_version", ""), h.get("new_version", ""),
                                h.get("source", ""), h.get("result", ""), h.get("error", "")])
            return True
        except Exception as e:
            log.error(f"CSV export: {e}")
            return False

    def export_html(self, path):
        try:
            parts = ['<!DOCTYPE html><html><head><meta charset="utf-8"><title>History</title>'
                     '<style>body{font-family:Segoe UI;background:#0f1117;color:#e8eaed;padding:24px}'
                     'h1{color:#22c55e}table{width:100%;border-collapse:collapse;margin-top:16px}'
                     'th{background:#1a1d24;padding:10px;text-align:left;color:#8b92a0}'
                     'td{padding:10px;border-bottom:1px solid #1e222b}'
                     '.ok{color:#22c55e}.fail{color:#ef4444}</style></head><body>'
                     '<h1>Update History</h1><table><tr><th>Date</th><th>Software</th><th>Previous</th>'
                     '<th>New</th><th>Source</th><th>Result</th><th>Error</th></tr>']
            for h in self.history:
                cls = "ok" if h.get("result") == "success" else "fail"
                parts.append(f'<tr><td>{h.get("timestamp","")}</td><td>{h.get("software_name","")}</td>'
                             f'<td>{h.get("old_version","")}</td><td>{h.get("new_version","")}</td>'
                             f'<td>{h.get("source","")}</td><td class="{cls}">{h.get("result","")}</td>'
                             f'<td>{h.get("error","")}</td></tr>')
            parts.append("</table></body></html>")
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(parts))
            return True
        except Exception as e:
            log.error(f"HTML export: {e}")
            return False


# ============================================================
# EXCLUDED MANAGER
# ============================================================
class ExcludedManager:
    def __init__(self):
        self.excluded = []
        self.load()

    def load(self):
        try:
            if EXCLUDED_FILE.exists():
                with open(EXCLUDED_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self.excluded = data
        except Exception as e:
            log.error(f"Excluded load: {e}")

    def save(self):
        try:
            with open(EXCLUDED_FILE, "w", encoding="utf-8") as f:
                json.dump(self.excluded, f, indent=2)
        except Exception as e:
            log.error(f"Excluded save: {e}")

    def add(self, name):
        if name not in self.excluded:
            self.excluded.append(name)
            self.save()

    def remove(self, name):
        if name in self.excluded:
            self.excluded.remove(name)
            self.save()

    def is_excluded(self, name):
        return name in self.excluded


# ============================================================
# SOFTWARE SCANNER
# ============================================================
class SoftwareScanner:
    REG_PATHS = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY),
    ]

    def __init__(self):
        self.software_list = []

    def _read_value(self, key, name):
        try:
            v, _ = winreg.QueryValueEx(key, name)
            return str(v).strip() if v else None
        except Exception:
            return None

    def scan_registry(self):
        found, seen = [], set()
        for hkey, path, flags in self.REG_PATHS:
            try:
                with winreg.OpenKey(hkey, path, 0, winreg.KEY_READ | flags) as key:
                    count = winreg.QueryInfoKey(key)[0]
                    for i in range(count):
                        try:
                            sub_name = winreg.EnumKey(key, i)
                            sub_path = f"{path}\\{sub_name}"
                            with winreg.OpenKey(hkey, sub_path, 0, winreg.KEY_READ | flags) as sub:
                                dn = self._read_value(sub, "DisplayName")
                                if not dn:
                                    continue
                                if self._read_value(sub, "SystemComponent") == "1":
                                    continue
                                if self._read_value(sub, "ParentKeyName"):
                                    continue

                                version = self._read_value(sub, "DisplayVersion") or ""
                                unique = f"{dn.lower()}|{version}".lower()
                                if unique in seen:
                                    continue
                                seen.add(unique)

                                found.append({
                                    "name": dn, "version": version,
                                    "publisher": self._read_value(sub, "Publisher") or "",
                                    "install_date": self._read_value(sub, "InstallDate") or "",
                                    "install_location": self._read_value(sub, "InstallLocation") or "",
                                    "uninstall_string": self._read_value(sub, "UninstallString") or "",
                                    "quiet_uninstall": self._read_value(sub, "QuietUninstallString") or "",
                                    "display_icon": self._read_value(sub, "DisplayIcon") or "",
                                    "estimated_size": self._read_value(sub, "EstimatedSize") or "",
                                    "url": self._read_value(sub, "URLInfoAbout") or "",
                                    "architecture": "64-bit" if flags == winreg.KEY_WOW64_64KEY else "32-bit",
                                    "registry_key": sub_path, "source": "registry",
                                    "winget_id": "", "available_version": "",
                                    "update_available": False, "update_source": "",
                                    "status": "unknown", "update_method": "",
                                    "update_size": "", "release_info": "",
                                })
                        except Exception:
                            continue
            except Exception as e:
                log.debug(f"Reg scan {path}: {e}")
                continue
        return found

    def scan_winget(self):
        installed, upgrades = {}, {}

        rc, _, _ = run_command(["winget", "--version"], timeout=15)
        if rc != 0:
            log.warning("Winget not available")
            return installed, upgrades

        # Installed list
        try:
            rc, out, _ = run_command(
                ["winget", "list", "--accept-source-agreements", "--disable-interactivity"],
                timeout=90)
            if rc == 0 and out:
                lines = out.splitlines()
                in_list = False
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith("Name") and "Id" in stripped:
                        in_list = True
                        continue
                    if stripped.startswith("---") and in_list:
                        continue
                    if not in_list or not stripped:
                        continue
                    if stripped.startswith("No installed"):
                        break
                    parts = re.split(r"\s{2,}", stripped)
                    if len(parts) >= 3:
                        name, pkg_id, version = parts[0], parts[1], parts[2]
                        if pkg_id and version:
                            installed[pkg_id.lower()] = {
                                "name": name, "id": pkg_id, "version": version
                            }
        except Exception as e:
            log.error(f"Winget list: {e}")

        # Available upgrades
        try:
            rc, out, _ = run_command(
                ["winget", "upgrade", "--include-unknown",
                 "--accept-source-agreements", "--disable-interactivity"],
                timeout=90)
            if rc == 0 and out:
                lines = out.splitlines()
                in_list = False
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith("Name") and "Id" in stripped:
                        in_list = True
                        continue
                    if stripped.startswith("---") and in_list:
                        continue
                    if not in_list or not stripped:
                        continue
                    if stripped.startswith("No installed") or "upgrades available" in stripped.lower():
                        continue
                    parts = re.split(r"\s{2,}", stripped)
                    if len(parts) >= 5:
                        name, pkg_id, curr, avail = parts[0], parts[1], parts[2], parts[3]
                        source = parts[4] if len(parts) > 4 else "winget"
                        if pkg_id:
                            upgrades[pkg_id.lower()] = {
                                "name": name, "id": pkg_id,
                                "current_version": curr,
                                "available_version": avail,
                                "source": source,
                            }
        except Exception as e:
            log.error(f"Winget upgrade: {e}")

        return installed, upgrades

    def scan(self):
        log.info("Starting software scan...")
        try:
            registry_apps = self.scan_registry()
        except Exception as e:
            log.error(f"Registry scan failed: {e}")
            registry_apps = []

        try:
            winget_installed, winget_upgrades = self.scan_winget()
        except Exception as e:
            log.error(f"Winget scan failed: {e}")
            winget_installed, winget_upgrades = {}, {}

        # Match winget IDs
        for app in registry_apps:
            an = app["name"].lower()
            for pid, pkg in winget_installed.items():
                pn = pkg["name"].lower()
                if an == pn or an in pn or pn in an:
                    app["winget_id"] = pkg["id"]
                    break

            if app["winget_id"]:
                pid_lower = app["winget_id"].lower()
                if pid_lower in winget_upgrades:
                    up = winget_upgrades[pid_lower]
                    app["available_version"] = up["available_version"]
                    app["update_available"] = True
                    app["update_source"] = up.get("source", "winget")
                    app["update_method"] = "winget"
                    app["status"] = "outdated"

        # Add winget-only packages
        reg_names = {a["name"].lower() for a in registry_apps}
        for pid, pkg in winget_installed.items():
            if pkg["name"].lower() not in reg_names:
                pid_lower = pkg["id"].lower()
                has_update = pid_lower in winget_upgrades
                registry_apps.append({
                    "name": pkg["name"], "version": pkg["version"],
                    "publisher": "", "install_date": "", "install_location": "",
                    "uninstall_string": "", "quiet_uninstall": "",
                    "display_icon": "", "estimated_size": "", "url": "",
                    "architecture": "", "registry_key": "", "source": "winget",
                    "winget_id": pkg["id"],
                    "available_version": winget_upgrades[pid_lower]["available_version"] if has_update else "",
                    "update_available": has_update,
                    "update_source": "winget" if has_update else "",
                    "status": "outdated" if has_update else "uptodate",
                    "update_method": "winget" if has_update else "",
                    "update_size": "", "release_info": "",
                })

        for app in registry_apps:
            if not app["update_available"]:
                app["status"] = "uptodate"

        self.software_list = registry_apps
        log.info(f"Scan complete: {len(registry_apps)} apps, "
                 f"{sum(1 for a in registry_apps if a['update_available'])} updates")
        return registry_apps


# ============================================================
# UPDATE ENGINE
# ============================================================
class UpdateEngine:
    def __init__(self, history):
        self.history = history

    def verify_source(self, pkg_id):
        if not pkg_id or not re.match(r"^[A-Za-z0-9._\-]+$", pkg_id):
            return False, "", "Invalid package ID"
        try:
            rc, out, err = run_command(
                ["winget", "show", "--id", pkg_id,
                 "--accept-source-agreements", "--disable-interactivity"],
                timeout=60)
            if rc != 0:
                return False, "", f"Package not found: {err}"
            m = re.search(r"Source:\s*(\S+)", out, re.IGNORECASE)
            source = m.group(1) if m else "winget"
            if source.lower() not in ("winget", "msstore"):
                return False, source, f"Untrusted source: {source}"
            return True, source, out
        except Exception as e:
            return False, "", str(e)

    def update_package(self, app, progress_cb=None):
        name = app["name"]
        pkg_id = app.get("winget_id", "")
        old_ver = app.get("version", "")
        new_ver = app.get("available_version", "")

        if not pkg_id:
            return False, "No winget ID. Manual update required."

        if progress_cb:
            progress_cb(5, f"Verifying {pkg_id}...")

        verified, source, detail = self.verify_source(pkg_id)
        if not verified:
            return False, f"Verification failed: {detail}"

        if progress_cb:
            progress_cb(20, f"Source: {source}")
            progress_cb(30, f"Running winget upgrade --id {pkg_id}")

        try:
            proc = subprocess.Popen(
                ["winget", "upgrade", "--id", pkg_id,
                 "--accept-package-agreements",
                 "--accept-source-agreements",
                 "--disable-interactivity", "--silent"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
            _, stderr = proc.communicate(timeout=600)
            rc = proc.returncode

            if progress_cb:
                progress_cb(85, "Verifying installation...")

            time.sleep(2)
            verified_ver = self._get_version(pkg_id)

            if progress_cb:
                progress_cb(100, "Complete")

            success = rc == 0
            self.history.add({
                "software_name": name, "old_version": old_ver,
                "new_version": verified_ver or new_ver,
                "source": source,
                "result": "success" if success else "failed",
                "error": stderr if not success else "",
            })

            return (True, f"Updated {name} to {verified_ver or new_ver}") if success \
                else (False, f"Failed (code {rc}): {stderr[:200]}")

        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except Exception:
                pass
            return False, "Update timed out"
        except Exception as e:
            return False, f"Update error: {e}"

    def _get_version(self, pkg_id):
        try:
            rc, out, _ = run_command(
                ["winget", "list", "--id", pkg_id,
                 "--accept-source-agreements", "--disable-interactivity"],
                timeout=30)
            if rc == 0:
                for line in out.splitlines():
                    if pkg_id.lower() in line.lower():
                        parts = re.split(r"\s{2,}", line.strip())
                        if len(parts) >= 3:
                            return parts[2].strip()
        except Exception:
            pass
        return ""


# ============================================================
# BACKGROUND MONITOR
# ============================================================
class BackgroundMonitor:
    def __init__(self, config, scanner, callback=None):
        self.config = config
        self.scanner = scanner
        self.callback = callback
        self.thread = None
        self.stop_event = threading.Event()
        self.running = False
        self._lock = threading.Lock()

    def start(self):
        with self._lock:
            if self.running:
                return
            self.running = True
            self.stop_event.clear()
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
            log.info("Background monitor started")

    def stop(self):
        with self._lock:
            self.stop_event.set()
            self.running = False
            log.info("Background monitor stopped")

    def _run(self):
        # Wait a bit before first background scan to avoid clash with startup scan
        self.stop_event.wait(60)
        while not self.stop_event.is_set():
            try:
                interval = max(1, self.config.get("scan_interval_hours", 6)) * 3600
                if self.callback:
                    self.callback("scan_start", None)
                apps = self.scanner.scan()
                updates = [a for a in apps if a["update_available"]]
                if self.callback:
                    self.callback("scan_complete", {
                        "total": len(apps), "updates": len(updates), "apps": apps
                    })
                self.config.set("last_scan_time", datetime.now().isoformat())
                self.config.set("next_scan_time",
                                (datetime.now() + timedelta(seconds=interval)).isoformat())
                self.stop_event.wait(interval)
            except Exception as e:
                log.error(f"Background scan error: {e}")
                self.stop_event.wait(300)


# ============================================================
# WIDGETS
# ============================================================
class ModernButton(tk.Canvas):
    def __init__(self, parent, text, command, bg, fg, hover_bg,
                 width=120, height=36, radius=8, font_size=10, bold=True):
        super().__init__(parent, width=width, height=height,
                         bg=parent.cget("bg") if hasattr(parent, "cget") else bg,
                         highlightthickness=0, bd=0)
        self.text = text
        self.command = command
        self.bg_color = bg
        self.fg_color = fg
        self.hover_bg = hover_bg
        self.radius = radius
        self.font_size = font_size
        self.bold = bold
        self.w = width
        self.h = height
        self._enabled = True
        self._draw(self.bg_color)
        self.bind("<Enter>", lambda e: self._enabled and self._draw(self.hover_bg))
        self.bind("<Leave>", lambda e: self._enabled and self._draw(self.bg_color))
        self.bind("<Button-1>", lambda e: self._enabled and self.command and self.command())
        self.configure(cursor="hand2")

    def _draw(self, color):
        self.delete("all")
        r = self.radius
        x1, y1, x2, y2 = 1, 1, self.w - 1, self.h - 1
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.create_polygon(pts, smooth=True, fill=color, outline="")
        self.create_text(self.w // 2, self.h // 2, text=self.text,
                         fill=self.fg_color,
                         font=("Segoe UI", self.font_size,
                               "bold" if self.bold else "normal"))


class SidebarButton(tk.Frame):
    def __init__(self, parent, icon, label, command, theme, active=False):
        self.theme = theme
        super().__init__(parent, bg=theme["sidebar_bg"], cursor="hand2")
        self.command = command
        self.active = active
        self.icon_lbl = tk.Label(self, text=icon, font=("Segoe UI", 16),
                                 bg=theme["sidebar_bg"], fg=theme["text_muted"])
        self.icon_lbl.pack(pady=(8, 1))
        self.text_lbl = tk.Label(self, text=label, font=("Segoe UI", 8),
                                 bg=theme["sidebar_bg"], fg=theme["text_muted"])
        self.text_lbl.pack(pady=(0, 8))
        self._update()
        for w in (self, self.icon_lbl, self.text_lbl):
            w.bind("<Button-1>", lambda e: self.command())
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)

    def _update(self):
        bg = self.theme["card_bg"] if self.active else self.theme["sidebar_bg"]
        fg = self.theme["accent"] if self.active else self.theme["text_muted"]
        self.configure(bg=bg)
        self.icon_lbl.configure(bg=bg, fg=fg)
        self.text_lbl.configure(bg=bg, fg=fg)

    def set_active(self, a):
        self.active = a
        self._update()

    def _enter(self, e):
        if not self.active:
            for w in (self, self.icon_lbl, self.text_lbl):
                w.configure(bg=self.theme["card_hover"])

    def _leave(self, e):
        self._update()


class AppCard(tk.Frame):
    def __init__(self, parent, app, theme, on_action=None):
        self.app = app
        self.theme = theme
        self.on_action = on_action
        super().__init__(parent, bg=theme["card_bg"],
                         highlightbackground=theme["card_border"],
                         highlightthickness=1)
        self._build()

    def _build(self):
        t = self.theme
        # Header
        hdr = tk.Frame(self, bg=t["card_bg"])
        hdr.pack(fill="x", padx=12, pady=(10, 4))

        tk.Label(hdr, text=self.app["name"][:30],
                 font=("Segoe UI", 9, "bold"),
                 bg=t["card_bg"], fg=t["text"], anchor="w",
                 wraplength=180).pack(side="left", fill="x", expand=True)

        dots = tk.Label(hdr, text="⋮", font=("Segoe UI", 12),
                        bg=t["card_bg"], fg=t["text_muted"], cursor="hand2")
        dots.pack(side="right")

        icon = tk.Label(hdr, text=self._icon_text(self.app["name"]),
                        font=("Segoe UI", 14),
                        bg=t["card_bg"], fg=t["accent"])
        icon.pack(side="right", padx=4)

        # Status row
        status = tk.Frame(self, bg=t["card_bg"])
        status.pack(fill="x", padx=12, pady=(2, 10))

        if self.app["update_available"]:
            badge_bg, badge_fg, badge_text = (t["badge_red_bg"],
                                              t["badge_red_fg"], "Outdated")
        else:
            badge_bg, badge_fg, badge_text = (t["badge_green_bg"],
                                              t["badge_green_fg"], "Up to date")

        tk.Label(status, text=badge_text, font=("Segoe UI", 7),
                 bg=badge_bg, fg=badge_fg, padx=8, pady=2).pack(side="left")

        if self.app["update_available"]:
            vt = f'{self.app["version"]}  →  {self.app["available_version"]}'
            vf = t["text"]
        else:
            vt = self.app["version"] or "—"
            vf = t["text_muted"]

        tk.Label(status, text=vt, font=("Segoe UI", 8),
                 bg=t["card_bg"], fg=vf).pack(side="left", padx=(6, 0))

        # Action icons
        acts = tk.Frame(status, bg=t["card_bg"])
        acts.pack(side="right")

        if self.app["update_available"]:
            up = tk.Label(acts, text="⬆", font=("Segoe UI", 10),
                          bg=t["card_bg"], fg=t["accent"], cursor="hand2")
            up.pack(side="left", padx=2)
            up.bind("<Button-1>", lambda e: self.on_action and self.on_action("update", self.app))

        info = tk.Label(acts, text="ⓘ", font=("Segoe UI", 10),
                        bg=t["card_bg"], fg=t["text_muted"], cursor="hand2")
        info.pack(side="left", padx=2)
        info.bind("<Button-1>", lambda e: self.on_action and self.on_action("info", self.app))

        exc = tk.Label(acts, text="⊘", font=("Segoe UI", 10),
                       bg=t["card_bg"], fg=t["text_muted"], cursor="hand2")
        exc.pack(side="left", padx=2)
        exc.bind("<Button-1>", lambda e: self.on_action and self.on_action("exclude", self.app))

    def _icon_text(self, name):
        n = name.lower()
        if "chrome" in n: return "🌐"
        if "firefox" in n: return "🦊"
        if "7-zip" in n or "7zip" in n: return "📦"
        if "adobe" in n or "acrobat" in n: return "📄"
        if "vlc" in n: return "🎬"
        if "discord" in n: return "💬"
        if "audacity" in n: return "🎵"
        if "microsoft" in n or "visual" in n: return "🪟"
        if "zoom" in n: return "📹"
        if "slack" in n: return "💼"
        if "spotify" in n: return "🎧"
        if "steam" in n: return "🎮"
        if "python" in n: return "🐍"
        if "git" in n: return "🔧"
        if "node" in n: return "⬢"
        if "java" in n: return "☕"
        return "📁"


# ============================================================
# MAIN APP
# ============================================================
class SmartPCUpdater(tk.Tk):
    def __init__(self):
        super().__init__()

        self.config_mgr = ConfigManager()
        self.history_mgr = HistoryManager()
        self.excluded_mgr = ExcludedManager()
        self.scanner = SoftwareScanner()
        self.update_engine = UpdateEngine(self.history_mgr)
        self.background_monitor = BackgroundMonitor(
            self.config_mgr, self.scanner, self._on_bg_event)

        self.theme = THEMES[self.config_mgr.get("theme", "dark")]
        self.current_page = "apps"
        self.all_apps: List[dict] = []
        self.filtered_apps: List[dict] = []
        self.sidebar_buttons: Dict[str, SidebarButton] = {}
        self.update_queue = queue.Queue()
        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="All Apps")
        self._scan_running = False
        self._first_scan_done = False
        self._poll_after_id = None
        self._progress_ctx = None

        self._setup_window()
        self._setup_styles()
        self._build_ui()
        self._start_polling()

        # Start background monitor (it waits 60s before first scan)
        if self.config_mgr.get("enable_background_scanning", True):
            self.background_monitor.start()

        # Initial scan
        self.after(300, self._start_scan)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # --------------------------------------------------------
    # WINDOW
    # --------------------------------------------------------
    def _setup_window(self):
        self.title(f"{APP_NAME} v{APP_VERSION}")
        geom = self.config_mgr.get("window_geometry", "1280x760")
        # Ensure sensible size on small screens
        try:
            w, h = geom.split("+")[0].split("x")
            w, h = int(w), int(h)
        except Exception:
            w, h = 1280, 760
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        w = min(w, sw - 40)
        h = min(h, sh - 80)
        w = max(w, 1100)
        h = max(h, 650)
        x = (sw - w) // 2
        y = max(0, (sh - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(1100, 650)
        self.configure(bg=self.theme["bg"])

    def _setup_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        t = self.theme
        style.configure("TScrollbar", background=t["scrollbar"],
                        troughcolor=t["bg"], bordercolor=t["bg"],
                        arrowcolor=t["text_muted"], relief="flat")
        style.map("TScrollbar", background=[("active", t["scrollbar_hover"])])
        style.configure("TCombobox", fieldbackground=t["input_bg"],
                        background=t["card_bg"], foreground=t["text"],
                        arrowcolor=t["text_muted"], borderwidth=0)
        style.map("TCombobox",
                  fieldbackground=[("readonly", t["input_bg"])],
                  selectbackground=[("readonly", t["card_bg"])],
                  selectforeground=[("readonly", t["text"])])

    # --------------------------------------------------------
    # UI BUILD
    # --------------------------------------------------------
    def _build_ui(self):
        t = self.theme
        main = tk.Frame(self, bg=t["bg"])
        main.pack(fill="both", expand=True)

        # Sidebar
        self.sidebar = tk.Frame(main, bg=t["sidebar_bg"], width=78)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Label(self.sidebar, text="🏠", font=("Segoe UI", 22),
                 bg=t["sidebar_bg"], fg=t["accent"]).pack(pady=(14, 8))

        for key, icon, label in [
            ("apps", "⊞", "Apps"), ("settings", "⚙", "Settings"),
            ("uninstaller", "🗑", "Uninstaller"),
            ("scheduler", "📅", "Scheduler"), ("about", "ⓘ", "About"),
        ]:
            btn = SidebarButton(self.sidebar, icon, label,
                                lambda k=key: self._switch_page(k),
                                t, active=(key == "apps"))
            btn.pack(fill="x", padx=4, pady=1)
            self.sidebar_buttons[key] = btn

        # Content
        self.content = tk.Frame(main, bg=t["bg"])
        self.content.pack(side="left", fill="both", expand=True)

        self._build_topbar()

        self.page_container = tk.Frame(self.content, bg=t["bg"])
        self.page_container.pack(fill="both", expand=True)

        self.pages = {}
        self._build_apps_page()
        self._build_settings_page()
        self._build_uninstaller_page()
        self._build_scheduler_page()
        self._build_about_page()

        self._build_footer()
        self._show_page("apps")

    def _build_topbar(self):
        t = self.theme
        top = tk.Frame(self.content, bg=t["header_bg"], height=58)
        top.pack(fill="x")
        top.pack_propagate(False)

        tf = tk.Frame(top, bg=t["header_bg"])
        tf.pack(side="left", padx=20, pady=12)

        self.apps_title = tk.Label(tf, text="My Apps", font=("Segoe UI", 16, "bold"),
                                   bg=t["header_bg"], fg=t["text"])
        self.apps_title.pack(side="left")

        self.apps_count_badge = tk.Label(tf, text="0", font=("Segoe UI", 9, "bold"),
                                         bg=t["card_bg"], fg=t["text_muted"],
                                         padx=8, pady=1)
        self.apps_count_badge.pack(side="left", padx=(8, 0))

        self.library_label = tk.Label(tf, text="App Library", font=("Segoe UI", 16, "bold"),
                                      bg=t["header_bg"], fg=t["text_muted"])
        self.library_label.pack(side="left", padx=(18, 0))

        self.library_count = tk.Label(tf, text="0", font=("Segoe UI", 9, "bold"),
                                      bg=t["card_bg"], fg=t["text_muted"],
                                      padx=8, pady=1)
        self.library_count.pack(side="left", padx=(6, 0))

        # Right controls
        r = tk.Frame(top, bg=t["header_bg"])
        r.pack(side="right", padx=20)

        self.filter_combo = ttk.Combobox(r, textvariable=self.filter_var,
                                         values=["All Apps", "Updates Available",
                                                 "Up to Date", "Outdated"],
                                         state="readonly", width=16,
                                         font=("Segoe UI", 9))
        self.filter_combo.pack(side="left", padx=(0, 8))
        self.filter_combo.bind("<<ComboboxSelected>>", lambda e: self._apply_filter())

        sf = tk.Frame(r, bg=t["input_bg"],
                      highlightbackground=t["card_border"], highlightthickness=1)
        sf.pack(side="left")

        self.search_entry = tk.Entry(sf, textvariable=self.search_var,
                                     font=("Segoe UI", 9), bg=t["input_bg"],
                                     fg=t["text"], insertbackground=t["text"],
                                     relief="flat", width=22, bd=0)
        self.search_entry.pack(side="left", padx=8, pady=6)
        self._setup_placeholder(self.search_entry, "Search...")
        self.search_var.trace_add("write", lambda *a: self._apply_filter())

        tk.Label(sf, text="🔍", font=("Segoe UI", 9),
                 bg=t["input_bg"], fg=t["text_muted"]).pack(side="right", padx=8)

        self.theme_btn = tk.Label(r, text="🌙" if self.config_mgr.get("theme") == "dark" else "☀",
                                  font=("Segoe UI", 12), bg=t["header_bg"], fg=t["text"],
                                  cursor="hand2", padx=8)
        self.theme_btn.pack(side="left", padx=(8, 0))
        self.theme_btn.bind("<Button-1>", lambda e: self._toggle_theme())

    def _setup_placeholder(self, entry, placeholder):
        def fi(e):
            if entry.get() == placeholder:
                entry.delete(0, "end")
                entry.configure(fg=self.theme["text"])

        def fo(e):
            if not entry.get():
                entry.insert(0, placeholder)
                entry.configure(fg=self.theme["text_dim"])

        entry.insert(0, placeholder)
        entry.configure(fg=self.theme["text_dim"])
        entry.bind("<FocusIn>", fi)
        entry.bind("<FocusOut>", fo)

    def _build_footer(self):
        t = self.theme
        f = tk.Frame(self.content, bg=t["sidebar_bg"], height=26)
        f.pack(fill="x", side="bottom")
        f.pack_propagate(False)
        tk.Label(f, text=f"DEVELOP BY: {DEVELOPER}  |  " + "  •  ".join(WEBSITES),
                 font=("Segoe UI", 7), bg=t["sidebar_bg"], fg=t["text_muted"]).pack(side="left", padx=12, pady=6)
        tk.Label(f, text=f"v{APP_VERSION}", font=("Segoe UI", 7),
                 bg=t["sidebar_bg"], fg=t["text_dim"]).pack(side="right", padx=12, pady=6)

    def _build_apps_page(self):
        t = self.theme
        page = tk.Frame(self.page_container, bg=t["bg"])
        ma = tk.Frame(page, bg=t["bg"])
        ma.pack(fill="both", expand=True, padx=12, pady=12)

        # Left: cards
        cc = tk.Frame(ma, bg=t["bg"])
        cc.pack(side="left", fill="both", expand=True)

        self.cards_canvas = tk.Canvas(cc, bg=t["bg"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(cc, orient="vertical",
                           command=self.cards_canvas.yview, style="TScrollbar")
        self.cards_frame = tk.Frame(self.cards_canvas, bg=t["bg"])

        self.cards_frame.bind("<Configure>",
                              lambda e: self.cards_canvas.configure(
                                  scrollregion=self.cards_canvas.bbox("all")))
        self._ccw = self.cards_canvas.create_window((0, 0), window=self.cards_frame, anchor="nw")
        self.cards_canvas.configure(yscrollcommand=sb.set)
        self.cards_canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.cards_canvas.bind("<Configure>",
                               lambda e: self.cards_canvas.itemconfig(self._ccw, width=e.width))

        def _mw(ev):
            self.cards_canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")

        self.cards_canvas.bind_all("<MouseWheel>", _mw, add="+")

        # Right: summary
        self.summary_panel = tk.Frame(ma, bg=t["card_bg"], width=260,
                                      highlightbackground=t["card_border"],
                                      highlightthickness=1)
        self.summary_panel.pack(side="right", fill="y", padx=(12, 0))
        self.summary_panel.pack_propagate(False)

        self._build_summary_panel()
        self.pages["apps"] = page

    def _build_summary_panel(self):
        t = self.theme
        for w in self.summary_panel.winfo_children():
            w.destroy()

        hdr = tk.Frame(self.summary_panel, bg=t["card_bg"])
        hdr.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(hdr, text="Summary", font=("Segoe UI", 12, "bold"),
                 bg=t["card_bg"], fg=t["text"]).pack(side="left")
        rs = tk.Label(hdr, text="↻ Re-Scan", font=("Segoe UI", 8),
                      bg=t["card_bg"], fg=t["text_muted"], cursor="hand2")
        rs.pack(side="right")
        rs.bind("<Button-1>", lambda e: self._start_scan())

        tk.Frame(self.summary_panel, bg=t["divider"], height=1).pack(fill="x", padx=16, pady=6)

        updates = sum(1 for a in self.all_apps if a["update_available"])
        up_to_date = len(self.all_apps) - updates

        sf = tk.Frame(self.summary_panel, bg=t["card_bg"])
        sf.pack(fill="x", padx=16, pady=(0, 6))
        self._stat_row(sf, "App to Update", str(updates), t["text"])
        self._stat_row(sf, "App to Install", "0", t["text_dim"])

        pf = tk.Frame(self.summary_panel, bg=t["card_bg"])
        pf.pack(fill="x", padx=16, pady=(6, 2))
        total = max(1, len(self.all_apps))
        pct = int((up_to_date / total) * 100)
        bar_bg = tk.Frame(pf, bg=t["progress_bg"], height=5)
        bar_bg.pack(fill="x")
        bar_bg.pack_propagate(False)
        tk.Frame(bar_bg, bg=t["accent"]).place(relwidth=pct / 100, relheight=1)
        tk.Label(pf, text=f"{up_to_date}/{total} Apps Up to date",
                 font=("Segoe UI", 7), bg=t["card_bg"], fg=t["text_muted"]).pack(anchor="w", pady=(4, 0))

        bf = tk.Frame(self.summary_panel, bg=t["card_bg"])
        bf.pack(fill="x", padx=16, pady=14)
        ModernButton(bf, "Start Updater ▶", self._start_update_all,
                     t["white"] if self.config_mgr.get("theme") == "dark" else t["accent"],
                     t["bg"] if self.config_mgr.get("theme") == "dark" else t["white"],
                     t["card_hover"], width=210, height=38, radius=7, font_size=10).pack(fill="x")

        wf = tk.Frame(self.summary_panel, bg=t["card_bg"])
        wf.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(wf, text="Microsoft Windows", font=("Segoe UI", 9, "bold"),
                 bg=t["card_bg"], fg=t["text"]).pack(anchor="w")
        tk.Label(wf, text=self._get_win_ver(), font=("Segoe UI", 7),
                 bg=t["card_bg"], fg=t["text_muted"]).pack(anchor="w")

        tk.Frame(self.summary_panel, bg=t["divider"], height=1).pack(fill="x", padx=16, pady=6)

        for label in ("Cache Location", "Portables Location"):
            row = tk.Frame(self.summary_panel, bg=t["card_bg"])
            row.pack(fill="x", padx=16, pady=3)
            tk.Label(row, text=label, font=("Segoe UI", 7),
                     bg=t["card_bg"], fg=t["text_muted"]).pack(side="left")
            tk.Label(row, text="✏ 📁", font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text_muted"], cursor="hand2").pack(side="right")

    def _stat_row(self, parent, label, value, fg):
        t = self.theme
        r = tk.Frame(parent, bg=t["card_bg"])
        r.pack(fill="x", pady=3)
        tk.Label(r, text=label, font=("Segoe UI", 8),
                 bg=t["card_bg"], fg=t["text_muted"]).pack(side="left")
        tk.Label(r, text=value, font=("Segoe UI", 8, "bold"),
                 bg=t["card_bg"], fg=fg).pack(side="right")

    def _get_win_ver(self):
        try:
            rc, out, _ = run_command(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_OperatingSystem).Caption + ' ' + (Get-CimInstance Win32_OperatingSystem).Version"],
                timeout=8)
            if rc == 0:
                return out.strip()
        except Exception:
            pass
        return "Windows"

    # --------------------------------------------------------
    # CARD RENDER
    # --------------------------------------------------------
    def _render_app_cards(self):
        if not hasattr(self, "cards_frame"):
            return
        t = self.theme
        try:
            for w in self.cards_frame.winfo_children():
                w.destroy()
        except Exception:
            return

        apps = self.filtered_apps if self.filtered_apps else self.all_apps
        self.apps_count_badge.configure(text=str(len(apps)))
        self.library_count.configure(text=str(len(self.scanner.software_list)))

        if not apps:
            tk.Label(self.cards_frame,
                     text="No software found.\nClick 'Re-Scan' to scan your system.",
                     font=("Segoe UI", 11), bg=t["bg"], fg=t["text_muted"],
                     justify="center").pack(pady=80)
            return

        cols = 3
        for idx, app in enumerate(apps):
            row, col = divmod(idx, cols)
            card = AppCard(self.cards_frame, app, t,
                           on_action=self._on_card_action)
            card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")

        for c in range(cols):
            self.cards_frame.grid_columnconfigure(c, weight=1, uniform="card")

    def _on_card_action(self, action, app):
        if action == "update":
            self._start_single_update(app)
        elif action == "info":
            self._show_app_info(app)
        elif action == "exclude":
            if messagebox.askyesno("Exclude", f"Exclude '{app['name']}' from updates?"):
                self.excluded_mgr.add(app["name"])
                self.all_apps = [a for a in self.all_apps if a["name"] != app["name"]]
                self._apply_filter()
                self._build_summary_panel()

    def _show_app_info(self, app):
        t = self.theme
        w = tk.Toplevel(self)
        w.title(f"Details - {app['name']}")
        w.geometry("520x540")
        w.configure(bg=t["bg"])
        w.transient(self)

        hdr = tk.Frame(w, bg=t["card_bg"])
        hdr.pack(fill="x", padx=16, pady=14)
        tk.Label(hdr, text=app["name"], font=("Segoe UI", 14, "bold"),
                 bg=t["card_bg"], fg=t["text"]).pack(anchor="w")
        tk.Label(hdr, text=app.get("publisher", "Unknown"),
                 font=("Segoe UI", 9), bg=t["card_bg"],
                 fg=t["text_muted"]).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(w, bg=t["card_bg"])
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        fields = [
            ("Installed Version", app.get("version") or "—"),
            ("Available Version", app.get("available_version") or "—"),
            ("Architecture", app.get("architecture") or "—"),
            ("Install Date", format_date(app.get("install_date"))),
            ("Install Location", app.get("install_location") or "—"),
            ("Update Source", app.get("update_source") or "—"),
            ("Winget ID", app.get("winget_id") or "—"),
            ("Status", app.get("status") or "—"),
        ]
        for label, val in fields:
            r = tk.Frame(body, bg=t["card_bg"])
            r.pack(fill="x", pady=5)
            tk.Label(r, text=label, font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text_muted"],
                     width=18, anchor="w").pack(side="left")
            tk.Label(r, text=val, font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text"], anchor="w",
                     wraplength=280, justify="left").pack(side="left", fill="x", expand=True)

        bf = tk.Frame(w, bg=t["bg"])
        bf.pack(fill="x", padx=16, pady=(0, 14))
        if app["update_available"]:
            ModernButton(bf, "Update Now",
                         lambda: (w.destroy(), self._start_single_update(app)),
                         t["accent"], t["white"], t["accent_hover"],
                         width=120, height=34).pack(side="left", padx=3)
        ModernButton(bf, "Close", w.destroy,
                     t["card_bg"], t["text"], t["card_hover"],
                     width=100, height=34).pack(side="right", padx=3)

    # --------------------------------------------------------
    # OTHER PAGES
    # --------------------------------------------------------
    def _build_settings_page(self):
        t = self.theme
        page = tk.Frame(self.page_container, bg=t["bg"])
        cv = tk.Canvas(page, bg=t["bg"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(page, orient="vertical", command=cv.yview, style="TScrollbar")
        inner = tk.Frame(cv, bg=t["bg"])
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=inner, anchor="nw", width=850)
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        tk.Label(inner, text="Settings", font=("Segoe UI", 20, "bold"),
                 bg=t["bg"], fg=t["text"]).pack(anchor="w", padx=24, pady=(24, 16))

        groups = [
            ("General", [
                ("start_with_windows", "Start with Windows", "Launch at system startup"),
                ("minimize_on_startup", "Minimize on Startup", "Start minimized"),
                ("minimize_to_tray", "Minimize to Tray", "Keep running in background"),
                ("enable_notifications", "Enable Notifications", "Show update notifications"),
            ]),
            ("Background Scanning", [
                ("enable_background_scanning", "Enable Background Scanning", "Auto-scan periodically"),
                ("check_updates_on_startup", "Check on Startup", "Scan when app starts"),
            ]),
            ("Update Behavior", [
                ("download_after_approval", "Download After Approval", "Download after confirmation"),
                ("ask_before_install", "Ask Before Install", "Confirm each install"),
                ("create_restore_point", "Create Restore Point", "Restore point before update"),
            ]),
        ]

        for gname, items in groups:
            gf = tk.Frame(inner, bg=t["card_bg"],
                          highlightbackground=t["card_border"], highlightthickness=1)
            gf.pack(fill="x", padx=24, pady=6)
            tk.Label(gf, text=gname, font=("Segoe UI", 11, "bold"),
                     bg=t["card_bg"], fg=t["text"]).pack(anchor="w", padx=16, pady=(12, 6))
            for key, label, desc in items:
                self._setting_row(gf, key, label, desc)
            if gname == "Background Scanning":
                self._interval_row(gf)

        # Theme
        tf = tk.Frame(inner, bg=t["card_bg"],
                      highlightbackground=t["card_border"], highlightthickness=1)
        tf.pack(fill="x", padx=24, pady=6)
        tk.Label(tf, text="Appearance", font=("Segoe UI", 11, "bold"),
                 bg=t["card_bg"], fg=t["text"]).pack(anchor="w", padx=16, pady=(12, 6))
        row = tk.Frame(tf, bg=t["card_bg"])
        row.pack(fill="x", padx=16, pady=8)
        tk.Label(row, text="Color Theme", font=("Segoe UI", 9),
                 bg=t["card_bg"], fg=t["text"]).pack(side="left")
        bf = tk.Frame(row, bg=t["card_bg"])
        bf.pack(side="right")
        for name, label in [("dark", "🌙 Dark"), ("light", "☀ Light")]:
            active = self.config_mgr.get("theme") == name
            bg = t["accent"] if active else t["input_bg"]
            fg = t["white"] if active else t["text"]
            b = tk.Label(bf, text=label, font=("Segoe UI", 8, "bold"),
                         bg=bg, fg=fg, padx=12, pady=5, cursor="hand2")
            b.pack(side="left", padx=3)
            b.bind("<Button-1>", lambda e, n=name: self._set_theme(n))

        self.pages["settings"] = page

    def _setting_row(self, parent, key, label, desc):
        t = self.theme
        r = tk.Frame(parent, bg=t["card_bg"])
        r.pack(fill="x", padx=16, pady=5)
        info = tk.Frame(r, bg=t["card_bg"])
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=label, font=("Segoe UI", 9),
                 bg=t["card_bg"], fg=t["text"]).pack(anchor="w")
        tk.Label(info, text=desc, font=("Segoe UI", 7),
                 bg=t["card_bg"], fg=t["text_muted"]).pack(anchor="w")

        var = tk.BooleanVar(value=self.config_mgr.get(key, False))
        tg = tk.Canvas(r, width=42, height=22, bg=t["card_bg"],
                       highlightthickness=0, bd=0)

        def draw():
            tg.delete("all")
            bgc = t["accent"] if var.get() else t["progress_bg"]
            tg.create_oval(2, 2, 20, 20, fill=bgc, outline="")
            tg.create_oval(22, 2, 40, 20, fill=bgc, outline="")
            tg.create_rectangle(10, 2, 32, 20, fill=bgc, outline="")
            kx = 30 if var.get() else 10
            tg.create_oval(kx - 7, 4, kx + 7, 18, fill=t["white"], outline="")

        def click(e):
            var.set(not var.get())
            draw()
            self.config_mgr.set(key, var.get())

        tg.bind("<Button-1>", click)
        tg.configure(cursor="hand2")
        draw()
        tg.pack(side="right")

    def _interval_row(self, parent):
        t = self.theme
        r = tk.Frame(parent, bg=t["card_bg"])
        r.pack(fill="x", padx=16, pady=5)
        info = tk.Frame(r, bg=t["card_bg"])
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text="Scan Interval", font=("Segoe UI", 9),
                 bg=t["card_bg"], fg=t["text"]).pack(anchor="w")
        tk.Label(info, text="How often to check", font=("Segoe UI", 7),
                 bg=t["card_bg"], fg=t["text_muted"]).pack(anchor="w")
        iv = tk.StringVar(value=f"{self.config_mgr.get('scan_interval_hours', 6)}h")
        cb = ttk.Combobox(r, textvariable=iv,
                          values=["1h", "3h", "6h", "12h", "24h"],
                          state="readonly", width=6)
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>",
                lambda e: self.config_mgr.set("scan_interval_hours",
                                              int(iv.get().replace("h", ""))))

    def _build_uninstaller_page(self):
        t = self.theme
        page = tk.Frame(self.page_container, bg=t["bg"])
        tk.Label(page, text="Uninstaller", font=("Segoe UI", 20, "bold"),
                 bg=t["bg"], fg=t["text"]).pack(anchor="w", padx=24, pady=(24, 6))
        tk.Label(page, text="Select software to uninstall",
                 font=("Segoe UI", 9), bg=t["bg"],
                 fg=t["text_muted"]).pack(anchor="w", padx=24, pady=(0, 12))

        lf = tk.Frame(page, bg=t["card_bg"],
                      highlightbackground=t["card_border"], highlightthickness=1)
        lf.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        cf = tk.Frame(lf, bg=t["card_bg"])
        cf.pack(fill="x", padx=14, pady=8)
        for txt, w in [("Name", 40), ("Version", 15), ("Publisher", 22), ("", 10)]:
            tk.Label(cf, text=txt, font=("Segoe UI", 8, "bold"),
                     bg=t["card_bg"], fg=t["text_muted"],
                     width=w, anchor="w").pack(side="left", padx=3)

        tk.Frame(lf, bg=t["divider"], height=1).pack(fill="x")

        self.uninstall_list = tk.Frame(lf, bg=t["card_bg"])
        self.uninstall_list.pack(fill="both", expand=True, padx=14, pady=6)
        self.pages["uninstaller"] = page

    def _render_uninstall_list(self):
        if not hasattr(self, "uninstall_list"):
            return
        t = self.theme
        for w in self.uninstall_list.winfo_children():
            w.destroy()
        for app in self.all_apps[:200]:
            r = tk.Frame(self.uninstall_list, bg=t["card_bg"])
            r.pack(fill="x", pady=1)
            tk.Label(r, text=app["name"][:45], font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text"], width=40, anchor="w").pack(side="left", padx=3)
            tk.Label(r, text=app.get("version", "—"), font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text_muted"], width=15, anchor="w").pack(side="left", padx=3)
            tk.Label(r, text=app.get("publisher", "")[:22], font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text_muted"], width=22, anchor="w").pack(side="left", padx=3)
            ub = tk.Label(r, text="Uninstall", font=("Segoe UI", 7, "bold"),
                          bg=t["danger_dim"], fg=t["danger"], padx=6, pady=2, cursor="hand2")
            ub.pack(side="right", padx=3)
            ub.bind("<Button-1>", lambda e, a=app: self._uninstall_app(a))

    def _uninstall_app(self, app):
        if not messagebox.askyesno("Confirm", f"Uninstall '{app['name']}'?"):
            return
        if not is_admin():
            messagebox.showwarning("Admin Required",
                                   "Restart the app as Administrator to uninstall software.")
            return
        cmd = app.get("quiet_uninstall") or app.get("uninstall_string")
        if not cmd:
            messagebox.showerror("Cannot Uninstall", "No uninstall command available.")
            return
        try:
            subprocess.Popen(cmd, shell=True)
            messagebox.showinfo("Started", f"Uninstall started for '{app['name']}'.")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _build_scheduler_page(self):
        t = self.theme
        page = tk.Frame(self.page_container, bg=t["bg"])
        tk.Label(page, text="Scheduler", font=("Segoe UI", 20, "bold"),
                 bg=t["bg"], fg=t["text"]).pack(anchor="w", padx=24, pady=(24, 6))
        tk.Label(page, text="Background monitor status",
                 font=("Segoe UI", 9), bg=t["bg"],
                 fg=t["text_muted"]).pack(anchor="w", padx=24, pady=(0, 12))

        card = tk.Frame(page, bg=t["card_bg"],
                        highlightbackground=t["card_border"], highlightthickness=1)
        card.pack(fill="x", padx=24, pady=6)

        info = tk.Frame(card, bg=t["card_bg"])
        info.pack(fill="x", padx=16, pady=14)

        tk.Label(info, text="Background Monitor", font=("Segoe UI", 11, "bold"),
                 bg=t["card_bg"], fg=t["text"]).pack(anchor="w")
        self.scheduler_status = tk.Label(info, text="Status: —", font=("Segoe UI", 9),
                                         bg=t["card_bg"], fg=t["text_muted"])
        self.scheduler_status.pack(anchor="w", pady=(6, 0))
        self.scheduler_last = tk.Label(info, text="Last scan: —", font=("Segoe UI", 8),
                                       bg=t["card_bg"], fg=t["text_muted"])
        self.scheduler_last.pack(anchor="w", pady=(2, 0))
        self.scheduler_next = tk.Label(info, text="Next scan: —", font=("Segoe UI", 8),
                                       bg=t["card_bg"], fg=t["text_muted"])
        self.scheduler_next.pack(anchor="w", pady=(2, 0))

        bf = tk.Frame(card, bg=t["card_bg"])
        bf.pack(fill="x", padx=16, pady=(0, 14))
        ModernButton(bf, "Start", self._start_monitor, t["accent"], t["white"],
                     t["accent_hover"], width=100, height=32).pack(side="left", padx=(0, 6))
        ModernButton(bf, "Stop", self._stop_monitor, t["danger"], t["white"],
                     "#dc2626", width=100, height=32).pack(side="left")

        self.pages["scheduler"] = page

    def _build_about_page(self):
        t = self.theme
        page = tk.Frame(self.page_container, bg=t["bg"])
        c = tk.Frame(page, bg=t["bg"])
        c.pack(expand=True)

        tk.Label(c, text="🏠", font=("Segoe UI", 52),
                 bg=t["bg"], fg=t["accent"]).pack(pady=(0, 6))
        tk.Label(c, text=APP_NAME, font=("Segoe UI", 20, "bold"),
                 bg=t["bg"], fg=t["text"]).pack()
        tk.Label(c, text=f"Version {APP_VERSION}", font=("Segoe UI", 10),
                 bg=t["bg"], fg=t["text_muted"]).pack(pady=(2, 20))
        tk.Label(c, text="Professional PC Software Updater",
                 font=("Segoe UI", 10), bg=t["bg"], fg=t["text"]).pack()

        cf = tk.Frame(c, bg=t["card_bg"],
                      highlightbackground=t["card_border"], highlightthickness=1)
        cf.pack(padx=30, pady=14)
        tk.Label(cf, text="DEVELOP BY:", font=("Segoe UI", 8),
                 bg=t["card_bg"], fg=t["text_muted"]).pack(pady=(14, 2))
        tk.Label(cf, text=DEVELOPER, font=("Segoe UI", 15, "bold"),
                 bg=t["card_bg"], fg=t["accent"]).pack(pady=(0, 10))
        for s in WEBSITES:
            tk.Label(cf, text=s, font=("Segoe UI", 9),
                     bg=t["card_bg"], fg=t["info"], cursor="hand2").pack(pady=1)
        tk.Frame(cf, bg=t["divider"], height=1).pack(fill="x", padx=16, pady=10)
        tk.Label(cf, text="© 2024 All Rights Reserved", font=("Segoe UI", 7),
                 bg=t["card_bg"], fg=t["text_dim"]).pack(pady=(0, 12))
        self.pages["about"] = page

    # --------------------------------------------------------
    # NAV / THEME
    # --------------------------------------------------------
    def _switch_page(self, name):
        self.current_page = name
        for k, b in self.sidebar_buttons.items():
            b.set_active(k == name)
        self._show_page(name)
        if name == "uninstaller":
            self._render_uninstall_list()
        elif name == "scheduler":
            self._update_scheduler_info()

    def _show_page(self, name):
        for n, p in self.pages.items():
            if n == name:
                p.pack(fill="both", expand=True)
            else:
                p.pack_forget()

    def _toggle_theme(self):
        cur = self.config_mgr.get("theme", "dark")
        self._set_theme("light" if cur == "dark" else "dark")

    def _set_theme(self, name):
        self.config_mgr.set("theme", name)
        self.theme_btn.configure(text="🌙" if name == "dark" else "☀")
        messagebox.showinfo("Theme Changed",
                            f"Theme set to {name.title()}.\n"
                            "Restart the app to apply fully.")

    # --------------------------------------------------------
    # FILTER
    # --------------------------------------------------------
    def _apply_filter(self):
        if not hasattr(self, "cards_frame"):
            return
        q = self.search_var.get().strip().lower()
        if q == "search...":
            q = ""
        f = self.filter_var.get()
        apps = self.all_apps
        if q:
            apps = [a for a in apps
                    if q in a["name"].lower() or q in a.get("publisher", "").lower()]
        if f == "Updates Available" or f == "Outdated":
            apps = [a for a in apps if a["update_available"]]
        elif f == "Up to Date":
            apps = [a for a in apps if not a["update_available"]]
        self.filtered_apps = apps
        self._render_app_cards()

    # --------------------------------------------------------
    # SCAN
    # --------------------------------------------------------
    def _start_scan(self):
        if self._scan_running:
            return
        self._scan_running = True
        self.apps_title.configure(text="Scanning...")
        self._show_scan_indicator()

        def run():
            try:
                apps = self.scanner.scan()
                self.update_queue.put(("scan_done", apps))
            except Exception as e:
                log.error(f"Scan error: {e}")
                self.update_queue.put(("scan_error", str(e)))

        threading.Thread(target=run, daemon=True).start()

    def _show_scan_indicator(self):
        if not hasattr(self, "cards_frame"):
            return
        try:
            for w in self.cards_frame.winfo_children():
                w.destroy()
        except Exception:
            return
        t = self.theme
        tk.Label(self.cards_frame,
                 text="🔍  Scanning installed software...\nPlease wait...",
                 font=("Segoe UI", 12), bg=t["bg"], fg=t["text_muted"],
                 justify="center").pack(pady=80)

    def _on_scan_complete(self, apps):
        self._scan_running = False
        excluded = self.excluded_mgr.excluded
        self.all_apps = [a for a in apps if a["name"] not in excluded]
        self.filtered_apps = []
        self.apps_title.configure(text="My Apps")
        self._render_app_cards()
        self._build_summary_panel()

        self.config_mgr.set("last_scan_time", datetime.now().isoformat())
        nxt = datetime.now() + timedelta(hours=self.config_mgr.get("scan_interval_hours", 6))
        self.config_mgr.set("next_scan_time", nxt.isoformat())

        updates = sum(1 for a in self.all_apps if a["update_available"])
        if updates > 0 and self._first_scan_done and self.config_mgr.get("enable_notifications", True):
            self._notify("Software Update Available!",
                         f"{updates} update(s) available.\nClick 'Updates Available' to view.")
        self._first_scan_done = True

    def _notify(self, title, message):
        try:
            n = tk.Toplevel(self)
            n.overrideredirect(True)
            n.attributes("-topmost", True)
            t = self.theme
            fr = tk.Frame(n, bg=t["card_bg"], highlightbackground=t["accent"], highlightthickness=2)
            fr.pack(fill="both", expand=True)
            tk.Label(fr, text=title, font=("Segoe UI", 10, "bold"),
                     bg=t["card_bg"], fg=t["accent"]).pack(anchor="w", padx=16, pady=(12, 4))
            tk.Label(fr, text=message, font=("Segoe UI", 8),
                     bg=t["card_bg"], fg=t["text"], justify="left",
                     wraplength=280).pack(anchor="w", padx=16, pady=(0, 10))
            bf = tk.Frame(fr, bg=t["card_bg"])
            bf.pack(fill="x", padx=16, pady=(0, 12))
            ModernButton(bf, "View", lambda: (n.destroy(), self.filter_var.set("Updates Available"),
                                              self._apply_filter()),
                         t["accent"], t["white"], t["accent_hover"],
                         width=70, height=28).pack(side="left", padx=(0, 4))
            ModernButton(bf, "Dismiss", n.destroy, t["card_bg"], t["text_muted"],
                         t["card_hover"], width=80, height=28).pack(side="left")
            n.update_idletasks()
            w = 340
            h = n.winfo_height()
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            n.geometry(f"{w}x{h}+{sw - w - 16}+{sh - h - 56}")
            self.after(8000, lambda: n.destroy() if n.winfo_exists() else None)
        except Exception as e:
            log.error(f"Notify: {e}")

    # --------------------------------------------------------
    # UPDATE
    # --------------------------------------------------------
    def _start_single_update(self, app):
        if not is_admin():
            if not messagebox.askyesno("Administrator Recommended",
                                       "Run as administrator for reliable updates.\n\nContinue?"):
                return
        if not app.get("winget_id"):
            messagebox.showwarning("Manual Update Required",
                                   f"No automated update available for '{app['name']}'.\n\n"
                                   "Update manually from the vendor's website.")
            return
        if not messagebox.askyesno("Confirm Update",
                                   f"Update '{app['name']}'?\n\n"
                                   f"Current: {app.get('version', '?')}\n"
                                   f"New: {app.get('available_version', '?')}\n"
                                   f"Source: {app.get('update_source', 'winget')}"):
            return
        self._show_progress(app)

    def _show_progress(self, app):
        t = self.theme
        w = tk.Toplevel(self)
        w.title(f"Updating {app['name']}")
        w.geometry("460x290")
        w.configure(bg=t["bg"])
        w.transient(self)
        w.grab_set()

        tk.Label(w, text=f"Updating {app['name']}",
                 font=("Segoe UI", 12, "bold"), bg=t["bg"],
                 fg=t["text"]).pack(pady=(16, 8))

        cv = tk.Canvas(w, width=380, height=20, bg=t["bg"],
                       highlightthickness=0, bd=0)
        cv.pack(pady=6)
        cv.create_rectangle(0, 0, 380, 20, fill=t["progress_bg"], outline="")
        bar = cv.create_rectangle(0, 0, 0, 20, fill=t["accent"], outline="")

        status = tk.Label(w, text="Preparing...", font=("Segoe UI", 9),
                          bg=t["bg"], fg=t["text_muted"])
        status.pack(pady=6)

        log_txt = tk.Text(w, height=5, bg=t["card_bg"], fg=t["text"],
                          font=("Consolas", 8), relief="flat", bd=0)
        log_txt.pack(fill="both", expand=True, padx=16, pady=(6, 14))

        self._progress_ctx = (cv, bar, status, log_txt, w)

        def progress(pct, msg):
            self.update_queue.put(("progress", (pct, msg)))

        def run():
            try:
                ok, msg = self.update_engine.update_package(app, progress_cb=progress)
                self.update_queue.put(("update_done", (ok, msg, app)))
            except Exception as e:
                self.update_queue.put(("update_done", (False, str(e), app)))

        threading.Thread(target=run, daemon=True).start()

    def _handle_progress(self, pct, msg):
        if not self._progress_ctx:
            return
        cv, bar, status, log_txt, w = self._progress_ctx
        try:
            cv.coords(bar, 0, 0, 380 * (pct / 100), 20)
            status.configure(text=f"{pct}% - {msg}")
            log_txt.insert("end", f"[{pct}%] {msg}\n")
            log_txt.see("end")
        except Exception:
            pass

    def _handle_update_done(self, ok, msg, app):
        if self._progress_ctx:
            cv, bar, status, log_txt, w = self._progress_ctx
            try:
                log_txt.insert("end", f"\n{'✅ SUCCESS' if ok else '❌ FAILED'}: {msg}\n")
                status.configure(text="Complete" if ok else "Failed")
                cv.coords(bar, 0, 0, 380, 20)
                cv.itemconfig(bar, fill=self.theme["accent"] if ok else self.theme["danger"])
            except Exception:
                pass
            self.after(1500, lambda: w.destroy() if w.winfo_exists() else None)
            self._progress_ctx = None

        if ok:
            messagebox.showinfo("Update Complete", msg)
            self._start_scan()
        else:
            messagebox.showerror("Update Failed", msg)

    def _start_update_all(self):
        updates = [a for a in self.all_apps if a["update_available"]]
        if not updates:
            messagebox.showinfo("No Updates", "All software is up to date!")
            return
        if not messagebox.askyesno("Confirm Bulk Update",
                                   f"Update {len(updates)} app(s)?\n\n" +
                                   "\n".join(f"• {a['name']}" for a in updates[:10]) +
                                   ("\n..." if len(updates) > 10 else "")):
            return

        def run():
            results = []
            for app in updates:
                if not app.get("winget_id"):
                    results.append((app, False, "No winget ID"))
                    continue
                ok, msg = self.update_engine.update_package(app)
                results.append((app, ok, msg))
            self.update_queue.put(("bulk_done", results))

        threading.Thread(target=run, daemon=True).start()

    def _handle_bulk_done(self, results):
        ok_c = sum(1 for _, ok, _ in results if ok)
        fail_c = len(results) - ok_c
        msg = f"Update Complete!\n\n✅ Success: {ok_c}\n❌ Failed: {fail_c}"
        if fail_c > 0:
            msg += "\n\nFailed:\n" + "\n".join(
                f"• {a['name']}: {e}" for a, ok, e in results if not ok)
        messagebox.showinfo("Bulk Update Results", msg)
        self._start_scan()

    # --------------------------------------------------------
    # SCHEDULER
    # --------------------------------------------------------
    def _start_monitor(self):
        self.background_monitor.start()
        messagebox.showinfo("Monitor Started", "Background monitoring active.")
        self._update_scheduler_info()

    def _stop_monitor(self):
        self.background_monitor.stop()
        messagebox.showinfo("Monitor Stopped", "Background monitoring stopped.")
        self._update_scheduler_info()

    def _update_scheduler_info(self):
        if not hasattr(self, "scheduler_status"):
            return
        if self.background_monitor.running:
            self.scheduler_status.configure(text="Status: ✅ Running",
                                            fg=self.theme["accent"])
        else:
            self.scheduler_status.configure(text="Status: ⛔ Stopped",
                                            fg=self.theme["danger"])
        last = self.config_mgr.get("last_scan_time")
        if last:
            try:
                dt = datetime.fromisoformat(last)
                self.scheduler_last.configure(
                    text=f"Last scan: {dt.strftime('%d-%b-%Y %H:%M')}")
            except Exception:
                pass
        nxt = self.config_mgr.get("next_scan_time")
        if nxt:
            try:
                dt = datetime.fromisoformat(nxt)
                self.scheduler_next.configure(
                    text=f"Next scan: {dt.strftime('%d-%b-%Y %H:%M')}")
            except Exception:
                pass

    # --------------------------------------------------------
    # QUEUE / LIFECYCLE
    # --------------------------------------------------------
    def _on_bg_event(self, evt, data):
        try:
            self.update_queue.put(("bg_" + evt, data))
        except Exception:
            pass

    def _start_polling(self):
        self._poll()

    def _poll(self):
        if not self.winfo_exists():
            return
        try:
            while True:
                evt, data = self.update_queue.get_nowait()
                if evt == "scan_done":
                    self._on_scan_complete(data)
                elif evt == "scan_error":
                    self._scan_running = False
                    self.apps_title.configure(text="My Apps")
                    messagebox.showerror("Scan Error", data)
                elif evt == "progress":
                    self._handle_progress(*data)
                elif evt == "update_done":
                    self._handle_update_done(*data)
                elif evt == "bulk_done":
                    self._handle_bulk_done(data)
        except queue.Empty:
            pass
        except Exception as e:
            log.error(f"Poll error: {e}")

        try:
            self._poll_after_id = self.after(100, self._poll)
        except Exception:
            self._poll_after_id = None

    def _on_close(self):
        try:
            self.config_mgr.set("window_geometry", self.geometry())
        except Exception:
            pass
        if self._poll_after_id:
            try:
                self.after_cancel(self._poll_after_id)
            except Exception:
                pass
        try:
            self.background_monitor.stop()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass


# ============================================================
# ENTRY
# ============================================================
def main():
    log.info(f"Starting {APP_NAME} v{APP_VERSION}")
    log.info(f"Admin: {is_admin()} | Python: {sys.version.split()[0]} | Platform: {sys.platform}")
    try:
        app = SmartPCUpdater()
        app.mainloop()
    except Exception as e:
        log.exception(f"Fatal: {e}")
        try:
            messagebox.showerror("Fatal Error",
                                 f"{e}\n\nLog: {LOG_FILE}")
        except Exception:
            pass


if __name__ == "__main__":
    main()
