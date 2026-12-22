# Nashta Point — Offline Desktop POS & Restaurant Management System

A complete, beginner-friendly, **100% offline** desktop POS and restaurant management system built with **Python, Tkinter, and SQLite3** for a Pakistani breakfast restaurant.

## Key Features
- **Single Admin / Owner Login** (no staff/cashier roles) with secure PBKDF2-HMAC-SHA256 hashing & first-run setup
- **100% Offline** — local SQLite database, native offline Canvas charts, local 80mm thermal receipts & backups
- **PKR (`Rs.`) & `Asia/Karachi` Time Zone** — all restaurant details editable in Settings
- **Fast POS Billing** — Dine-in & Takeaway, discounts, optional tax & charges, split payments (Cash, JazzCash, Easypaisa, Bank Transfer), partial payments, cash change calculator, unique integer product keys, and keyboard shortcuts (`F2`, `F4`, `F9`, `F10`, `Ctrl+N`)
- **Kitchen Order Management (KDS)** — local preparation tracking without altering payment records
- **Table Management** — prevents assigning multiple active dine-in orders to the same table
- **Product, Category, Ingredient Inventory & Recipe Management** — unit conversion (`kg`/`g`, `litre`/`ml`, `pcs`), automatic recipe stock deduction (never double-deducts!), reversal on cancellation/refund, wastage & low-stock alerts
- **Suppliers, Purchases & Expenses** — purchases update inventory & weighted average cost; operating expenses stay strictly separate from sales & purchases
- **Reports & Exports** — Sales, Payments, Expenses, Inventory & Profit & Loss (`Net Sales - COGS - Operating Expenses`) with CSV & Excel export
- **80mm Thermal Receipt Printing** — preview mode, USB device, LAN TCP, Serial, and CUPS printing with graceful error handling & test print
- **Safe Database Backup & Restore** — SQLite online Backup API, integrity validation, automatic pre-restore safety backup

> **Temporarily hidden in this delivery:** Inventory, Recipes, Purchases, Suppliers, and Expenses are not shown in the navigation. Their source modules remain included.

## Quick Start

```bash
cd /path/to/nashta-point-pos
python3 main.py
```

On Windows, open a terminal in the extracted project folder and run `python main.py`.
On first launch, create your single Owner/Admin username & password. You can optionally check **"Load editable sample Nashta menu, tables & ingredients"** to start with starter items (all editable!).

## Windows Client Delivery (No commands for client)

The client should receive a single file: **`NashtaPointPOS_Setup.exe`**. They download it, double-click it, and the installer creates a desktop shortcut automatically.

**How to produce the installer (owner/build machine):**
- **Easiest (no Windows PC needed):** Push to GitHub and run the **Actions → Build Windows Installer** workflow (`.github/workflows/windows-installer.yml`). Download the artifact, extract `NashtaPointPOS_Setup.exe`, then upload it to Google Drive and share the link.
- **On a Windows PC:** Install Python 3.10+ and [Inno Setup 6](https://jrsoftware.org/isinfo.php), then double-click `build-windows-installer.bat` (or run `python scripts/build_windows_release.py`). The installer is created at `dist/installer/NashtaPointPOS_Setup.exe`.

See [Client Share Instructions](docs/CLIENT_SHARE_INSTRUCTIONS.md) for the exact owner/client steps.

> Note: The Windows installer must be built on Windows (the GitHub Actions workflow handles this). A Linux build will not run on Windows.

## Run Automated Tests

```bash
python3 -m unittest discover -s tests -v
```

## Documentation
- [Installation Guide](docs/INSTALLATION_GUIDE.md)
- [User Manual](docs/USER_MANUAL.md)
- [Database Documentation](docs/DATABASE_DOCS.md)
- [Technical Documentation](docs/TECHNICAL_DOCS.md)
- [Testing Report](docs/TESTING_REPORT.md)
