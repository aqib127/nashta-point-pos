# Nashta Point POS — Installation & Deployment Guide

## 1. Requirements
- **Python 3.10+** with Tkinter (`python3-tk` on Ubuntu/Debian)
- **No internet required** to run after setup
- **Zero mandatory third-party packages** (optional: `Pillow`, `pyserial`, `openpyxl`, `pyinstaller`)

## 2. Running from Source

### Linux (Ubuntu / Debian)
```bash
sudo apt update && sudo apt install -y python3 python3-tk
cd /path/to/nashta-point-pos
python3 main.py
```

### Windows
1. Install Python 3.10+ from python.org (check **"Add Python to PATH"** and keep **tcl/tk and IDLE** selected).
2. Open Command Prompt inside the project folder and run:
   ```cmd
   python main.py
   ```

## 3. Where Your Business Data Is Stored
Your database, backups, receipts, logs, and uploaded images are stored **separately from the program files** so updating the app never deletes your sales records:

- **Linux:** `~/.local/share/NashtaPoint/`
- **Windows:** `%APPDATA%\NashtaPoint\`
- **macOS:** `~/Library/Application Support/NashtaPoint/`

Subfolders inside `NashtaPoint/`:
- `db/nashta_point.db` — live SQLite database
- `backups/` — manual, automatic, and pre-restore safety backups
- `receipts/` — saved `.txt` copies of printed/previewed receipts
- `assets/products/` & `assets/logos/` — uploaded images
- `logs/nashta_point.log` — error & startup log

## 4. Packaging for Client Delivery (Google Drive, no client commands)

**Goal:** share one Google Drive link; the client downloads one file, opens it, and gets a desktop app with a desktop shortcut.

### What the client receives
- A single Windows installer: `NashtaPointPOS_Setup.exe`

### What the client does (no Python / no terminal)
1. Download `NashtaPointPOS_Setup.exe` from the Google Drive link.
2. Double-click it (if SmartScreen appears: **More info → Run anyway**, only for trusted sources).
3. Complete the setup wizard.
4. Launch from the **desktop shortcut** (or Start Menu). The app is ready to use.

The installer creates a desktop shortcut and Start Menu entry automatically (per-user install, no admin required).

### How the owner/build machine produces the installer
The Windows installer must be built on Windows.

**Option A — GitHub Actions (recommended, no local Windows setup):**
1. Push this repo to GitHub.
2. Go to **Actions → Build Windows Installer → Run workflow**.
3. Download the `NashtaPointPOS-Windows-Installer` artifact and extract `NashtaPointPOS_Setup.exe`.
4. Upload `NashtaPointPOS_Setup.exe` to Google Drive and share the link.

**Option B — On a Windows PC (Python 3.10+ and Inno Setup 6 required):**
- Double-click `build-windows-installer.bat`, or run:
```cmd
python -m pip install pyinstaller
python scripts/build_windows_release.py
```
Output: `dist/installer/NashtaPointPOS_Setup.exe`.

To build only the standalone app for the current operating system:

```bash
python3 -m venv .venv
.venv/bin/pip install pyinstaller
# Optional enhancements:
# .venv/bin/pip install Pillow pyserial openpyxl
.venv/bin/python scripts/build_exe.py
```
The compiled app will appear in `dist/NashtaPointPOS/`. Do not distribute a Linux build to a Windows client.

## 5. Configuring an 80mm Thermal Printer
Open **Settings → 80mm Thermal Printer** and choose your mode:
- **preview** (default): saves `.txt` receipt and shows an on-screen 80mm preview
- **device**: direct USB/device path (e.g., `/dev/usb/lp0`)
- **network**: LAN thermal printer IP and port (default `9100`)
- **serial**: COM/TTY serial port (requires `pyserial`)
- **cups**: sends to OS print queue using `lp`

Click **Save & Print Test Receipt** to verify column alignment.
