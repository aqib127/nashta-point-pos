"""Main application controller, service container, and sidebar navigation shell."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox
from typing import Dict, List, Optional, Tuple

from config.app_config import APP_TITLE, ensure_app_dirs, get_default_db_path
from database.db import DatabaseManager
from database.migrations import initialize_database
from services.audit_service import AuditService
from services.auth_service import AuthService
from services.backup_service import BackupService
from services.expense_service import ExpenseService
from services.inventory_service import InventoryService
from services.order_service import OrderService
from services.payment_service import PaymentService
from services.printer_service import PrinterService
from services.product_service import ProductService
from services.purchase_service import PurchaseService
from services.recipe_service import RecipeService
from services.report_service import ReportService
from services.settings_service import SettingsService
from services.supplier_service import SupplierService
from services.table_service import TableService
from ui.theme import COLORS, FONTS, apply_theme
from ui.widgets import ScrollableFrame


@dataclass
class AppContext:
    """Dependency container holding the DB and all business services."""

    data_dir: Path
    db: DatabaseManager
    settings: SettingsService
    audit: AuditService
    auth: AuthService
    products: ProductService
    tables: TableService
    inventory: InventoryService
    recipes: RecipeService
    suppliers: SupplierService
    purchases: PurchaseService
    payments: PaymentService
    orders: OrderService
    expenses: ExpenseService
    reports: ReportService
    printer: PrinterService
    backups: BackupService

    def currency(self) -> str:
        return self.settings.get_currency_symbol()

    def restaurant_name(self) -> str:
        return self.settings.get("restaurant_name", "Nashta Point").strip() or "Nashta Point"


def build_app_context(data_dir: Path | None = None, db_path: Path | None = None) -> AppContext:
    """Initialize persistent folders, SQLite schema, and all services."""
    dirs = ensure_app_dirs(data_dir)
    target_db = db_path or get_default_db_path(dirs["root"])
    db = DatabaseManager(target_db)
    initialize_database(db)

    settings = SettingsService(db, dirs["root"])
    audit = AuditService(db)
    auth = AuthService(db)
    products = ProductService(db, dirs["root"])
    tables = TableService(db)
    inventory = InventoryService(db)
    recipes = RecipeService(db)
    suppliers = SupplierService(db)
    purchases = PurchaseService(db)
    payments = PaymentService(db)
    orders = OrderService(db, settings, inventory, tables)
    expenses = ExpenseService(db)
    reports = ReportService(db)
    printer = PrinterService(settings, dirs["root"])
    backups = BackupService(db, settings)

    return AppContext(
        data_dir=dirs["root"],
        db=db,
        settings=settings,
        audit=audit,
        auth=auth,
        products=products,
        tables=tables,
        inventory=inventory,
        recipes=recipes,
        suppliers=suppliers,
        purchases=purchases,
        payments=payments,
        orders=orders,
        expenses=expenses,
        reports=reports,
        printer=printer,
        backups=backups,
    )


# Exact 16 navigation modules required by the Master Prompt
NAV_ITEMS: List[Tuple[str, str]] = [
    ("dashboard", "Dashboard"),
    ("pos", "POS / New Order"),
    ("orders", "Orders"),
    ("kitchen", "Kitchen Orders"),
    ("tables", "Table Management"),
    ("products", "Products"),
    ("categories", "Categories"),
    # Temporarily hidden sections; routes and views remain available for re-enabling.
    # ("inventory", "Inventory"),
    # ("recipes", "Recipes"),
    # ("purchases", "Purchases"),
    # ("suppliers", "Suppliers"),
    # ("expenses", "Expenses"),
    ("reports", "Reports"),
    ("settings", "Settings"),
    ("backup", "Backup and Restore"),
]


class NashtaPointApp:
    """Root Tkinter desktop application window with authentication gate."""

    def __init__(self, root: tk.Tk, ctx: Optional[AppContext] = None) -> None:
        self.root = root
        self.ctx = ctx or build_app_context()
        self.style = apply_theme(self.root)

        self.root.title(f"{self.ctx.restaurant_name()} — Offline POS & Management")
        self.root.geometry("1280x780")
        self.root.minsize(1024, 650)

        self._shell_frame: Optional[tk.Frame] = None
        self._content_frame: Optional[tk.Frame] = None
        self._nav_buttons: Dict[str, tk.Button] = {}
        self._views: Dict[str, tk.Frame] = {}
        self._current_key: str = ""
        self._brand_label: Optional[tk.Label] = None
        self._admin_label: Optional[tk.Label] = None
        self._topbar: Optional[tk.Frame] = None

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show_auth_screen()

    def _clear_root(self) -> None:
        for widget in self.root.winfo_children():
            widget.destroy()
        self._shell_frame = None
        self._content_frame = None
        self._nav_buttons.clear()
        self._views.clear()
        self._current_key = ""
        self._brand_label = None
        self._admin_label = None
        self._topbar = None

    def show_auth_screen(self) -> None:
        """Protect all application screens until Admin/Owner logs in."""
        from ui.views.auth_view import AuthView

        self._clear_root()
        view = AuthView(self.root, self.ctx, on_success=self.show_main_shell)
        view.pack(fill="both", expand=True)

    def show_main_shell(self) -> None:
        """Render the sidebar navigation and active module workspace."""
        if not self.ctx.auth.is_authenticated():
            self.show_auth_screen()
            return

        self._clear_root()
        self.refresh_window_title()

        self._shell_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self._shell_frame.pack(fill="both", expand=True)

        # Top bar
        self._topbar = tk.Frame(self._shell_frame, bg=COLORS["sidebar_bg"], height=62)
        self._topbar.pack(fill="x")
        self._topbar.pack_propagate(False)
        brand = tk.Frame(self._topbar, bg=COLORS["sidebar_bg"])
        brand.pack(side="left", fill="y", padx=18)
        logo = tk.Frame(brand, bg=COLORS["primary"], width=38, height=38)
        logo.pack(side="left", anchor="center", padx=(0, 10))
        logo.pack_propagate(False)
        tk.Label(
            logo,
            text="NP",
            font=FONTS["small_bold"],
            fg="#FFFFFF",
            bg=COLORS["primary"],
        ).pack(expand=True)
        brand_text = tk.Frame(brand, bg=COLORS["sidebar_bg"])
        brand_text.pack(side="left", anchor="center")
        self._brand_label = tk.Label(
            brand_text,
            text=self.ctx.restaurant_name(),
            font=FONTS["heading"],
            fg="#FFFFFF",
            bg=COLORS["sidebar_bg"],
            anchor="w",
        )
        self._brand_label.pack(anchor="w")
        tk.Label(
            brand_text,
            text="RESTAURANT POS",
            font=FONTS["small"],
            fg=COLORS["sidebar_muted"],
            bg=COLORS["sidebar_bg"],
        ).pack(anchor="w")

        top_right = tk.Frame(self._topbar, bg=COLORS["sidebar_bg"])
        top_right.pack(side="right", fill="y", padx=20)
        self._admin_label = tk.Label(
            top_right,
            text="",
            font=FONTS["small_bold"],
            fg="#FFFFFF",
            bg=COLORS["sidebar_bg"],
        )
        self._admin_label.pack(side="right", padx=(16, 0), pady=19)
        tk.Label(
            top_right,
            text="●  Offline mode",
            font=FONTS["small_bold"],
            fg="#6EE7B7",
            bg=COLORS["sidebar_bg"],
        ).pack(side="right", pady=19)

        # Main area: navigation sidebar and active workspace
        main = tk.Frame(self._shell_frame, bg=COLORS["bg"])
        main.pack(fill="both", expand=True)
        sidebar = tk.Frame(main, bg=COLORS["sidebar_bg"], width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text="WORKSPACE",
            font=FONTS["small_bold"],
            fg=COLORS["sidebar_muted"],
            bg=COLORS["sidebar_bg"],
        ).pack(anchor="w", padx=18, pady=(20, 9))

        session = self.ctx.auth.current_session
        admin_name = session.full_name if session else "Owner / Admin"
        self._admin_label.configure(text=f"●  {admin_name}")

        # Scrollable nav buttons area so smaller laptop screens never hide Logout
        nav_scroll = ScrollableFrame(sidebar, bg=COLORS["sidebar_bg"])
        nav_scroll.pack(fill="both", expand=True)

        nav_icons = {
            "dashboard": "▦",
            "pos": "▣",
            "orders": "≡",
            "kitchen": "✦",
            "tables": "▤",
            "products": "◇",
            "categories": "▦",
            "reports": "▥",
            "settings": "⚙",
            "backup": "↻",
        }
        for key, label in NAV_ITEMS:
            btn = tk.Button(
                nav_scroll.inner,
                text=f"  {nav_icons.get(key, '•')}    {label}",
                anchor="w",
                bg=COLORS["sidebar_bg"],
                fg=COLORS["sidebar_text"],
                activebackground=COLORS["sidebar_hover"],
                activeforeground="#FFFFFF",
                font=FONTS["nav"],
                relief="flat",
                bd=0,
                padx=12,
                pady=10,
                cursor="hand2",
                command=lambda k=key: self.navigate(k),
            )
            btn.pack(fill="x", padx=6, pady=1)
            self._nav_buttons[key] = btn

        tk.Frame(sidebar, bg=COLORS["sidebar_hover"], height=1).pack(fill="x", padx=12, pady=6)
        logout_btn = tk.Button(
            sidebar,
            text="  ⇥    Logout",
            anchor="w",
            bg=COLORS["sidebar_bg"],
            fg="#FCA5A5",
            activebackground="#4B2638",
            activeforeground="#FFFFFF",
            font=FONTS["nav_bold"],
            relief="flat",
            bd=0,
            padx=12,
            pady=9,
            cursor="hand2",
            command=self._handle_logout,
        )
        logout_btn.pack(fill="x", padx=6, pady=(2, 10))

        # Right main workspace area
        self._content_frame = tk.Frame(main, bg=COLORS["bg"])
        self._content_frame.pack(side="left", fill="both", expand=True)

        # Global quick keyboard shortcut: Ctrl+N opens POS / New Order
        self.root.bind("<Control-n>", lambda _e: self.navigate("pos") if self.ctx.auth.is_authenticated() else None)
        self.navigate("dashboard")

    def refresh_window_title(self) -> None:
        name = self.ctx.restaurant_name()
        self.root.title(f"{name} — Offline POS & Management")
        if self._brand_label is not None and self._brand_label.winfo_exists():
            self._brand_label.configure(text=name)
        if self._admin_label is not None and self._admin_label.winfo_exists():
            session = self.ctx.auth.current_session
            self._admin_label.configure(text=f"●  {session.full_name if session else 'Owner'}")

    def _create_view(self, key: str) -> tk.Frame:
        parent = self._content_frame
        assert parent is not None
        if key == "dashboard":
            from ui.views.dashboard_view import DashboardView
            return DashboardView(parent, self.ctx, on_navigate=self.navigate)
        if key == "pos":
            from ui.views.pos_view import POSView
            return POSView(parent, self.ctx, on_order_saved=lambda: None)
        if key == "orders":
            from ui.views.orders_view import OrdersView
            return OrdersView(parent, self.ctx)
        if key == "kitchen":
            from ui.views.kitchen_view import KitchenView
            return KitchenView(parent, self.ctx)
        if key == "tables":
            from ui.views.tables_view import TablesView
            return TablesView(parent, self.ctx, on_open_pos=lambda: self.navigate("pos"))
        if key == "products":
            from ui.views.products_view import ProductsView
            return ProductsView(parent, self.ctx)
        if key == "categories":
            from ui.views.categories_view import CategoriesView
            return CategoriesView(parent, self.ctx)
        if key == "inventory":
            from ui.views.inventory_view import InventoryView
            return InventoryView(parent, self.ctx)
        if key == "recipes":
            from ui.views.recipes_view import RecipesView
            return RecipesView(parent, self.ctx)
        if key == "purchases":
            from ui.views.purchases_view import PurchasesView
            return PurchasesView(parent, self.ctx)
        if key == "suppliers":
            from ui.views.suppliers_view import SuppliersView
            return SuppliersView(parent, self.ctx)
        if key == "expenses":
            from ui.views.expenses_view import ExpensesView
            return ExpensesView(parent, self.ctx)
        if key == "reports":
            from ui.views.reports_view import ReportsView
            return ReportsView(parent, self.ctx)
        if key == "settings":
            from ui.views.settings_view import SettingsView
            return SettingsView(parent, self.ctx, on_settings_changed=self.refresh_window_title)
        if key == "backup":
            from ui.views.backup_view import BackupView
            return BackupView(parent, self.ctx, on_restored=self.refresh_window_title)
        raise KeyError(f"Unknown navigation key: {key}")

    def navigate(self, key: str) -> None:
        if not self.ctx.auth.is_authenticated():
            self.show_auth_screen()
            return
        if self._content_frame is None:
            return

        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(bg=COLORS["sidebar_active"], fg="#FFFFFF", font=FONTS["nav_bold"])
            else:
                btn.configure(bg=COLORS["sidebar_bg"], fg=COLORS["sidebar_text"], font=FONTS["nav"])

        if key not in self._views:
            self._views[key] = self._create_view(key)

        for k, frame in self._views.items():
            if k == key:
                frame.pack(fill="both", expand=True)
                if hasattr(frame, "refresh"):
                    try:
                        frame.refresh()
                    except Exception as exc:
                        messagebox.showerror("Error", f"Failed to load {key}: {exc}", parent=self.root)
            else:
                frame.pack_forget()
        self._current_key = key

    def _handle_logout(self) -> None:
        if messagebox.askyesno("Logout", "Are you sure you want to log out?", parent=self.root):
            self.ctx.auth.logout()
            self.show_auth_screen()

    def _on_close(self) -> None:
        try:
            self.ctx.backups.create_auto_backup_if_enabled()
        except Exception:
            pass
        self.root.destroy()
