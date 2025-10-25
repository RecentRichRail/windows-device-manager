import socket
import threading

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
        servicemanager.LogMsg(  # type: ignore
            servicemanager.EVENTLOG_INFORMATION_TYPE,  # type: ignore
            servicemanager.PYS_SERVICE_STARTED,  # type: ignore
            (self._svc_name_, ""),
        )
        self.main()

    def main(self):
        app = create_app()
        host = app.config.get("SERVER_HOST", "0.0.0.0")
        port = int(app.config.get("SERVER_PORT", 8080))

        # Note: For production services, consider waitress or a proper WSGI server.
        def run():
            app.run(host=host, port=port, use_reloader=False)

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)  # type: ignore


if __name__ == "__main__":  # pragma: no cover
    win32serviceutil.HandleCommandLine(FlaskService)  # type: ignore
