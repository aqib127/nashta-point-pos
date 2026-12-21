# Nashta Point POS — Database Documentation

## Overview
- **Engine:** SQLite 3 with `WAL` journal mode, `PRAGMA foreign_keys = ON`, and `BEGIN IMMEDIATE` atomic transactions.
- **Schema Version:** `1` (tracked in `schema_migrations`).
- **Core Tables (17):**

| # | Table | Purpose |
|---|---|---|
| 1 | `admin_users` | Single Owner/Admin login account (PBKDF2-SHA256 hash) |
| 2 | `categories` | Menu categories (Breakfast / Nashta, Tea and Beverages, Additional Items, etc.) |
| 3 | `products` | Menu items with price, availability, active flag, optional local image path |
| 4 | `orders` | Sales headers, unique `bill_number`, totals, COGS snapshot, cancel/refund metadata |
| 5 | `order_items` | Sold line items with snapshot `unit_price` and `unit_cost_snapshot` |
| 6 | `payments` | Payment & refund entries (`PAYMENT` / `REFUND`), split & partial payment support |
| 7 | `restaurant_tables` | Dine-in tables (`Available` / `Occupied`, unique `table_number`) |
| 8 | `ingredients` | Raw stock items (`kg`, `g`, `litre`, `ml`, `pcs`), min stock level, weighted avg cost |
| 9 | `recipes` | Product recipe header (`yield_qty`) |
| 10 | `recipe_items` | Ingredient quantity & unit required per recipe |
| 11 | `stock_movements` | Immutable inventory ledger (`OPENING`, `PURCHASE`, `SALE_DEDUCTION`, `SALE_REVERSAL`, `WASTAGE`, `ADJUSTMENT_IN`, `ADJUSTMENT_OUT`) |
| 12 | `suppliers` | Supplier contacts |
| 13 | `purchases` | Ingredient purchase orders (separate from operating expenses) |
| 14 | `purchase_items` | Purchase line items |
| 15 | `expenses` | Operating expenses (Electricity, Gas, Water, Shop Rent, etc.) |
| 16 | `settings` | Key-value configurable business, tax, printer, and backup settings |
| 17 | `audit_logs` | Traceable log of setup, login, password changes, edits, cancellations, refunds, backups |

## Key Integrity Guarantees
- **No silent deletion of sales:** Orders stay in `orders`; cancellations record `cancel_reason` + `cancelled_at`; refunds insert a negative `REFUND` entry in `payments`.
- **No double stock deduction:** `orders.stock_deducted` and `orders.stock_reversed` flags guard idempotency inside the same transaction.
- **No double-booked dine-in tables:** Active dine-in order conflict check executes inside the order-creation transaction.
- **Safe backups:** Uses SQLite's online `Connection.backup()` API + `PRAGMA integrity_check` + required table verification.
