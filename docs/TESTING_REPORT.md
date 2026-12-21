# Nashta Point POS — Testing Report

## 1. Test Environment
- **OS:** Linux (headless sandbox, no `DISPLAY` attached)
- **Python:** 3.14.4 (built-in `tkinter`, `sqlite3`, `unittest`, `zoneinfo`)
- **Command Run:**
  ```bash
  python3 -m compileall -q config database utils services ui scripts tests main.py && python3 -m unittest discover -s tests -v
  ```
- **Result:** **22 / 22 automated tests PASSED** in 3.504s (0 failures, 0 errors).

## 2. Verified Test Coverage

| Test Module | What Was Verified | Status |
|---|---|---|
| `test_auth_and_settings.py` (4 tests) | First-run single Admin setup, PBKDF2-SHA256 hashing (no plaintext), blocking second Admin account, weak password rejection, login/logout/change password, settings persistence (`Rs.`, `Asia/Karachi`, tax) | PASS |
| `test_catalog_and_tables.py` (2 tests) | Category & product CRUD, duplicate name prevention, negative price rejection, availability/active toggles, table uniqueness, double-booking prevention, active table deactivation block, table release on order completion | PASS |
| `test_orders_payments_kitchen.py` (7 tests) | Sample bill calculation (Rs. 600 total, Rs. 1,000 received, Rs. 400 change), split payment (Rs. 600 Cash + Rs. 400 JazzCash), digital overpayment rejection, partial payment + later settlement, duplicate `bill_number` DB constraint, negative qty/price rejection, kitchen updates isolated from payment records, cancel & refund preserving history | PASS |
| `test_inventory_recipes_purchases.py` (3 tests) | Unit conversions (`kg`/`g`, `litre`/`ml`, incompatible unit rejection), 2 Anda Paratha deduction (2 eggs, 300 g flour, 40 ml oil), idempotent non-double deduction, cancel reversal, supplier purchase stock-in + payment settlement, wastage tracking, low-stock alerts | PASS |
| `test_expenses_and_reports.py` (2 tests) | P&L exact math (`Gross Sales - Discounts - Refunds = Net Sales`, `Net Sales - COGS = Gross Profit`, `Gross Profit - Operating Expenses = Net Profit`), purchases excluded from immediate operating expenses, CSV export, missing-recipe estimated profit flag | PASS |
| `test_printer_and_backup.py` (3 tests) | 80mm receipt formatting & column alignment, graceful printer error handling without losing the saved order, SQLite online Backup API, integrity validation, corrupt backup rejection, safe restore creating pre-restore safety backup | PASS |
| `test_gui_smoke.py` (1 test) | Clean import of all 46 Python & Tkinter UI view modules | PASS |

## 3. Receipt Output Sample Verified
42-column 80mm thermal receipt rendered cleanly for `NP-000001` (Anda Paratha ×2, Chai ×2, Chana ×1 → Subtotal Rs. 600, Received Rs. 1,000, Change Rs. 400).

## 4. Not Yet Tested in Headless Environment (Manual Checklist for You)
- Visual GUI click-through on a desktop monitor with `DISPLAY` active (run `python3 main.py`).
- Printing to a physical 80mm USB / LAN / Serial thermal printer (configure in **Settings → 80mm Thermal Printer** and click **Save & Print Test Receipt**).
- Building the standalone executable with PyInstaller (requires installing `pyinstaller` inside `.venv`).
- Optional `.xlsx` export with `openpyxl` (CSV fallback works out of the box).
