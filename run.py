from app import create_app

app = create_app()

if __name__ == "__main__":
    host = app.config.get("SERVER_HOST", "0.0.0.0")
    port = int(app.config.get("SERVER_PORT", 8080))
    debug = bool(app.config.get("SERVER_DEBUG", False))
    app.run(host=host, port=port, debug=debug)
