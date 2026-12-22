# Client Share Instructions (Owner)

This project is prepared so the **client does not need Python, pip, or any command line**.

## What to share with the client
Share **one file only** on Google Drive:

- `NashtaPointPOS_Setup.exe` (Windows installer)

## How to produce that file (one-time, on Windows)

### Option A — Easiest (GitHub, no local setup)
1. Push this project to GitHub.
2. Open the repository on GitHub → **Actions** → **Build Windows Installer**.
3. Click **Run workflow**.
4. When it finishes, download the `NashtaPointPOS-Windows-Installer` artifact.
5. Extract it to get `NashtaPointPOS_Setup.exe`.
6. Upload `NashtaPointPOS_Setup.exe` to Google Drive and share the link.

### Option B — Build on a Windows PC
Requirements on the build PC (owner/build machine only): Python 3.10+ and Inno Setup 6.
1. Open the project folder on Windows.
2. Double-click `build-windows-installer.bat` (or run it).
3. The installer will be created at:
   `dist\installer\NashtaPointPOS_Setup.exe`
4. Upload that file to Google Drive and share the link.

> Note: The Windows installer must be built on Windows. It cannot be built on Linux/macOS.

## What the client does
1. Download `NashtaPointPOS_Setup.exe` from your Google Drive link.
2. Double-click it.
3. If Windows SmartScreen appears, click **More info** → **Run anyway** (only for installers you trust).
4. Finish the setup wizard.
5. The app is installed and a **desktop shortcut** is created automatically.
6. Open **Nashta Point POS** from the desktop shortcut.

No Python, no terminal, no extra commands.

## Client data safety
The app stores its database, backups, receipts, and settings in the user's Windows app data folder:
`%APPDATA%\NashtaPoint\`

This means uninstalling/reinstalling/updating the app does not delete business records.
