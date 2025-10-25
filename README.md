# Windows Device Manager (Headless)

A small Flask web server and API for headless Windows machines to check status, reboot/shutdown remotely, and self-update from GitHub. Designed to run as a Windows Service so it starts before user logon.

## Features

- Simple web UI to view status and trigger actions
- REST API endpoints for automation
- Token-protected actions via `X-API-Key`
- Reboot and shutdown (Windows-native commands)
- Status: uptime, CPU, memory, disks, IPs, version
- Self-update via `git pull` or download zip from GitHub
- Run as Windows Service (pywin32) or via NSSM

## Endpoints

- GET `/` – UI
- GET `/api/health` – health probe
- GET `/api/status` – JSON status
- POST `/api/reboot` – reboot the machine
- POST `/api/shutdown` – shutdown the machine
- POST `/api/update` – check and apply update

Protected endpoints require header `X-API-Key: <your key>` if configured.

## Quick start (Windows)

1) Install Python 3.11+ and Git.

2) Clone or copy this repo to the Windows machine.

3) Open PowerShell in the project folder and create a virtualenv:

```powershell
py -3 -m venv .venv
. .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4) Copy and configure `config.yaml` from the example:

```yaml
cp config.example.yaml config.yaml
# then edit config.yaml
```

5) Run in a console (for a quick test):

```powershell
python run.py
```

Browse to `http://<machine-ip>:8080`. Enter your API key and try Reboot/Shutdown/Update.

## Run as a Windows Service (before logon)

Two options:

### Option A: NSSM (simple and robust)

1) Download NSSM from https://nssm.cc/download and install (or copy `nssm.exe` to a folder in PATH).

2) Install the service:

```powershell
nssm install WindowsDeviceManager
# In the GUI (or set via command):
#   Application: <fullpath>\.venv\Scripts\python.exe
#   Arguments: run.py
#   AppDirectory: <fullpath-to-project>
#   Startup directory: <fullpath-to-project>
#   I/O: log to files (optional)
```

3) Configure recovery (restart on failure) and set Start type to Automatic.

4) Start the service:

```powershell
nssm start WindowsDeviceManager
```

NSSM lets the app self-restart during updates using `nssm restart WindowsDeviceManager`.

### Option B: Native Windows Service (pywin32)

This repo includes `service.py` to run the Flask app as a Windows Service:

```powershell
python service.py install
python service.py start
# To stop/remove:
python service.py stop
python service.py remove
```

Note: For production, use a proper Windows-capable WSGI server (e.g., Waitress) instead of Flask’s built-in server inside a service.

## Firewall

Allow inbound traffic to the chosen port (default 8080):

```powershell
New-NetFirewallRule -DisplayName "WDM Web" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow
```

## Security

- Set a strong `server.api_key` and keep the service bound to your LAN.
- Consider restricting access via firewall or VPN.
- The reboot/shutdown actions are powerful—protect your API.

## Updates

- `method: git` – if the folder is a Git repo, the server will `git fetch`/`git pull` on POST `/api/update`.
  - The updater will protect `config.yaml`: if it’s tracked, it will be untracked (`git rm --cached`) and marked `skip-worktree` so your local settings (like API key) are never overwritten by pulls.
  - Best practice: keep `config.yaml` out of git (it’s in `.gitignore`) and use `config.example.yaml` as the committed template.
- `method: zip` – the server downloads the repo ZIP for the configured branch and overlays files, preserving `config.yaml`.
- After a successful update, the app attempts to restart itself (via NSSM if available, otherwise re-exec).

## Remote Power On (Important)

A running program cannot power on a machine that is off. For remote power-on:

- Enable Wake-on-LAN (WoL) in BIOS/UEFI and Windows NIC settings.
- Use another device on the same network to send a WoL magic packet to this PC’s MAC address.
- Alternatively, consider hardware options (Intel AMT/vPro, IPMI, or a smart plug combined with BIOS "Restore on AC Power" set to Power On), depending on your needs.

This server covers remote shutdown/reboot and health checks while the OS is running.

## Development

- App entry: `run.py`
- Flask app factory: `app/__init__.py`
- Routes: `app/routes.py`
- System actions & status: `app/system.py`
- Updater: `app/update.py`
- UI: `templates/index.html`, `static/main.js`

## API examples

```bash
# Status
curl http://<ip>:8080/api/status

# Reboot
curl -X POST -H "X-API-Key: <key>" http://<ip>:8080/api/reboot

# Shutdown
curl -X POST -H "X-API-Key: <key>" http://<ip>:8080/api/shutdown

# Update
curl -X POST -H "X-API-Key: <key>" http://<ip>:8080/api/update
```

## License

MIT
