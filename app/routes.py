from __future__ import annotations

from flask import Blueprint, jsonify, request, current_app, render_template, abort

from .system import (
    get_status,
    request_reboot,
    request_shutdown,
    request_restart_self,
)
from .update import UpdateManager


bp = Blueprint("main", __name__)


def _authorized() -> bool:
    expected = current_app.config.get("API_KEY")
    if not expected:
        # no API key set -> allow
        return True
    token = request.headers.get("X-API-Key") or request.args.get("api_key")
    return token == expected


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/api/health")
def health():
    return jsonify({"status": "ok"})


@bp.route("/api/status")
def status():
    return jsonify(get_status(current_app.config))


@bp.route("/api/reboot", methods=["POST"]) 
def reboot():
    if not _authorized():
        abort(401)
    request_reboot()
    return jsonify({"ok": True, "action": "rebooting"})


@bp.route("/api/shutdown", methods=["POST"]) 
def shutdown():
    if not _authorized():
        abort(401)
    request_shutdown()
    return jsonify({"ok": True, "action": "shutting down"})


@bp.route("/api/update", methods=["POST"]) 
def update():
    if not _authorized():
        abort(401)
    updater = UpdateManager(current_app.config.get("UPDATE_CFG", {}))
    result = updater.check_and_apply()
    if result.get("updated"):
        # Attempt to restart after the response is sent
        request_restart_self(current_app.config.get("SERVICE_CFG", {}))
    return jsonify(result)
