import socket
import threading
import traceback

try:
    import win32event
    import win32service
    import win32serviceutil
    import servicemanager
except Exception as e:  # pragma: no cover - only available on Windows
    win32event = None  # type: ignore
    win32service = None  # type: ignore
    win32serviceutil = None  # type: ignore
    servicemanager = None  # type: ignore

from app import create_app


def _safe_log_info(message: str) -> None:
    try:
        if servicemanager is not None:
            try:
                servicemanager.LogInfoMsg(message)  # type: ignore
            except Exception:
                # Fallback to generic LogMsg signature if available
                try:
                    servicemanager.LogMsg(message)  # type: ignore
                except Exception:
                    pass
    except Exception:
        pass


class FlaskService(win32serviceutil.ServiceFramework):  # type: ignore
    _svc_name_ = "WindowsDeviceManager"
    _svc_display_name_ = "Windows Device Manager"
    _svc_description_ = "Headless web API/UI to manage Windows power and updates."

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)  # type: ignore
        self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)  # type: ignore
        self.thread = None

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)  # type: ignore
        win32event.SetEvent(self.hWaitStop)  # type: ignore

    def SvcDoRun(self):
        # Announce start pending to avoid 1053 during longer init
        try:
            self.ReportServiceStatus(win32service.SERVICE_START_PENDING)  # type: ignore
        except Exception:
            pass
        try:
            # Prefer a simple info message; some environments lack the event constants
            _safe_log_info(f"{self._svc_display_name_} starting…")
        except Exception:
            pass
        try:
            self.main()
        except Exception as e:
            try:
                if servicemanager is not None:
                    servicemanager.LogErrorMsg(  # type: ignore
                        f"Service main crashed: {e}\n{traceback.format_exc()}"
                    )
            except Exception:
                pass
            # Signal stop on failure
            try:
                self.ReportServiceStatus(win32service.SERVICE_STOPPED)  # type: ignore
            except Exception:
                pass

    def main(self):
        app = create_app()
        host = app.config.get("SERVER_HOST", "0.0.0.0")
        port = int(app.config.get("SERVER_PORT", 8080))

        # Note: For production services, consider waitress or a proper WSGI server.
        def run():
            try:
                try:
                    # Prefer a production WSGI server if available
                    from waitress import serve  # type: ignore

                    serve(app, host=host, port=port, threads=4)
                except Exception:
                    # Fallback to Flask's built-in server
                    app.run(host=host, port=port, use_reloader=False)
            except Exception as e:
                try:
                    if servicemanager is not None:
                        servicemanager.LogErrorMsg(  # type: ignore
                            f"Web server crashed: {e}\n{traceback.format_exc()}"
                        )
                except Exception:
                    pass
                # Wake service stopper
                try:
                    win32event.SetEvent(self.hWaitStop)  # type: ignore
                except Exception:
                    pass

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        # Report running once the thread is started
        try:
            self.ReportServiceStatus(win32service.SERVICE_RUNNING)  # type: ignore
        except Exception:
            pass
        win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)  # type: ignore


if __name__ == "__main__":  # pragma: no cover
    win32serviceutil.HandleCommandLine(FlaskService)  # type: ignore
