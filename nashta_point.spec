# -*- mode: python ; coding: utf-8 -*-
# PyInstaller specification for Nashta Point Offline Desktop POS.
# Build with:  pyinstaller nashta_point.spec
#
# IMPORTANT: User business data (SQLite DB, backups, receipts, logos) is stored
# in the OS app-data folder (~/.local/share/NashtaPoint on Linux,
# %APPDATA%\NashtaPoint on Windows) — completely separate from the executable!

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets')],
    hiddenimports=['zoneinfo', 'sqlite3', 'tkinter', 'tkinter.ttk'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'unittest'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='NashtaPointPOS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='NashtaPointPOS',
)
