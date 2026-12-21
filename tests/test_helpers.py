"""Shared test fixture helpers using isolated temporary directories."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from database.seed import seed_sample_data
from ui.app import AppContext, build_app_context


def make_test_ctx(seed: bool = True) -> tuple[AppContext, Path]:
    tmp = Path(tempfile.mkdtemp(prefix="nashta_test_"))
    ctx = build_app_context(data_dir=tmp, db_path=tmp / "db" / "test.db")
    if seed:
        seed_sample_data(ctx.db)
    return ctx, tmp


def cleanup_tmp(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)
