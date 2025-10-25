import os
import copy
import yaml
from flask import Flask


def _load_yaml(path: str) -> dict:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
    except Exception:
        pass
    return {}


def _deep_merge(a: dict, b: dict) -> dict:
    # returns a copy of a with b overlayed (b wins)
    res = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(res.get(k), dict):
            res[k] = _deep_merge(res[k], v)
        else:
            res[k] = v
    return res


def create_app(config_path: str | None = None) -> Flask:
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    app = Flask(
        __name__,
        static_folder=os.path.join(base_dir, "static"),
        template_folder=os.path.join(base_dir, "templates"),
    )

    # Load defaults from example, then overlay with user config.yaml
    example_cfg = _load_yaml(os.path.join(base_dir, "config.example.yaml"))
    user_cfg = _load_yaml(config_path or os.path.join(base_dir, "config.yaml"))
    cfg = _deep_merge(example_cfg, user_cfg)
    server_cfg = cfg.get("server", {})

    # Flask config / app settings
    # Prefer environment variable for secrets, then user config, then example default
    app.config["API_KEY"] = os.getenv("API_KEY", server_cfg.get("api_key", ""))
    app.config["UPDATE_CFG"] = cfg.get("update", {})
    app.config["SERVICE_CFG"] = cfg.get("service", {})
    app.config["SERVER_HOST"] = os.getenv("HOST", server_cfg.get("host", "0.0.0.0"))
    app.config["SERVER_PORT"] = int(os.getenv("PORT", server_cfg.get("port", 8080)))
    app.config["SERVER_DEBUG"] = bool(server_cfg.get("debug", False))

    from .routes import bp as routes_bp

    app.register_blueprint(routes_bp)
    return app
