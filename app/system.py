from __future__ import annotations

import datetime
import os
import platform
import socket
import subprocess
import threading
import time
from typing import Any, Dict, List

import psutil

try:
    # version.py is at project root
    from .. import version as version_mod
except Exception:  # pragma: no cover - fallback if relative import fails
    class version_mod:  # type: ignore
        __version__ = "0.0.0"


def _format_uptime(seconds: int) -> str:
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts: List[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def get_status(app_cfg: dict) -> Dict[str, Any]:
    boot_time = psutil.boot_time()
    uptime = int(time.time() - boot_time)
    cpu = psutil.cpu_percent(interval=0.2)
    vm = psutil.virtual_memory()

    disks: List[Dict[str, Any]] = []
    for p in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(p.mountpoint)
            disks.append(
                {
                    "device": p.device,
                    "mount": p.mountpoint,
                    "total": u.total,
                    "used": u.used,
                    "percent": u.percent,
                }
            )
        except PermissionError:
            continue

    addrs: List[Dict[str, str]] = []
    for ifname, ifaddrs in psutil.net_if_addrs().items():
        for a in ifaddrs:
            if getattr(a, "family", None) == socket.AF_INET:
                addrs.append({"iface": ifname, "ip": a.address})

    svc_cfg = app_cfg.get("SERVICE_CFG", {}) if isinstance(app_cfg, dict) else {}

    return {
        "hostname": socket.gethostname(),
        "os": platform.platform(),
        "uptime_seconds": uptime,
        "uptime_human": _format_uptime(uptime),
        "cpu_percent": cpu,
        "memory": {"total": vm.total, "available": vm.available, "percent": vm.percent},
        "disks": disks,
        "network": addrs,
        "version": getattr(version_mod, "__version__", "0.0.0"),
        "service": {"manager": svc_cfg.get("manager", "auto"), "name": svc_cfg.get("name", "")},
        "time_utc": datetime.datetime.utcnow().isoformat() + "Z",
    }


def _spawn(cmd: list[str]) -> bool:
    try:
        subprocess.Popen(cmd, shell=False)
        return True
    except Exception:
        return False


def request_reboot() -> None:
    if platform.system() == "Windows":
        _spawn(["shutdown", "/r", "/t", "0"])
    else:
        _spawn(["sudo", "reboot"])


def request_shutdown() -> None:
    if platform.system() == "Windows":
        _spawn(["shutdown", "/s", "/t", "0"])
    else:
        _spawn(["sudo", "shutdown", "-h", "now"])


def request_restart_self(service_cfg: dict | None = None) -> None:
    svc_cfg = service_cfg or {}
    mgr = svc_cfg.get("manager", "auto")
    svc_name = svc_cfg.get("name", "")

    def _restart():
        # Give the HTTP response time to flush
        time.sleep(1.0)
        # Try NSSM if configured/allowed
        if mgr in ("auto", "nssm") and svc_name:
            try:
                subprocess.run(["nssm", "restart", svc_name], check=False)
                return
            except Exception:
                pass
        # Fallback: re-exec current process
        try:
            python = os.sys.executable
            os.execv(python, [python] + os.sys.argv)
        except Exception:
            os._exit(0)

    t = threading.Thread(target=_restart, daemon=True)
    t.start()
