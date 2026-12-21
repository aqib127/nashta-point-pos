# Nashta Point POS — Technical Documentation

## Architecture
The app follows a clean layered desktop architecture:

1. **`config/`** — Persistent OS app-data paths, `Asia/Karachi` timezone, domain constants, default settings.
2. **`database/`** — Thread-safe `DatabaseManager`, 17-table schema, versioned migration runner, optional sample data seeder.
3. **`utils/`** — PBKDF2 security helpers, unit conversion (`kg`/`g`, `litre`/`ml`, `pcs`), formatting & CSV/XLSX export, validators.
4. **`services/`** — Pure business logic with zero Tkinter dependency (fully testable headlessly!):
   - `AuthService`, `SettingsService`, `AuditService`
   - `ProductService`, `TableService`
   - `InventoryService`, `RecipeService`, `SupplierService`, `PurchaseService`
   - `OrderService`, `PaymentService`, `ExpenseService`, `ReportService`
   - `PrinterService`, `BackupService`
5. **`ui/`** — Native Tkinter desktop UI (`theme.py`, `widgets.py`, `charts.py`, `app.py`, and 16 modular screens in `ui/views/`).
6. **`tests/`** — Automated `unittest` suite covering every service and financial/inventory invariant.

## Financial Calculation Rules
- `Subtotal = sum(quantity × unit_price)`
- `Tax = (Subtotal - Discount) × (tax_percent / 100)` (only when `tax_enabled == 1`)
- `Final Total = Subtotal - Discount + Tax + Additional Charges`
- `Net Sales = Gross Sales - Discounts - Refunds`
- `COGS = Cost of ingredients consumed by sold products` (captured at deduction time)
- `Gross Profit = Net Sales - COGS`
- `Net Profit = Gross Profit - Operating Expenses`
- Supplier **Purchases** update inventory & weighted average cost — they are **never** double-counted as immediate operating expenses.
- When any sold item lacks a recipe or positive ingredient cost, `cogs_is_estimated = 1` and the UI explicitly labels profit figures as **Estimated**.
