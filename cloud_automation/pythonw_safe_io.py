#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/pythonw_safe_io.py
================================================================================
Shared Windows `pythonw.exe` safety guardrails for cloud_automation modules:
  1. `ensure_pythonw_safe_stdio()`: Prevents silent crashes when `sys.stdout` or
     `sys.stderr` is `None` (default under `pythonw.exe`), redirecting both safely
     to a UTF-8 log file (or `os.devnull` fallback) before calling `.reconfigure()`.
  2. `WINDOWS_CREATE_NO_WINDOW` / `WINDOWS_BELOW_NORMAL_NO_WINDOW`: Standard
     Windows subprocess `creationflags` preventing console flashes and
     `-1073741510` (`STATUS_CONTROL_C_EXIT`) aborts under Task Scheduler.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

WINDOWS_CREATE_NO_WINDOW: int = (
    getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
)
WINDOWS_BELOW_NORMAL_NO_WINDOW: int = (
    (0x00004000 | WINDOWS_CREATE_NO_WINDOW) if sys.platform == "win32" else 0
)

_DEFAULT_LOG_PATH = Path(__file__).resolve().parent.parent / "data" / "pythonw_cloud_automation.log"


def ensure_pythonw_safe_stdio(log_file: Optional[Path] = None) -> None:
    """Guarantees non-None UTF-8 `sys.stdout` & `sys.stderr` under Windows `pythonw.exe`."""
    if sys.platform == "win32":
        if sys.stdout is None or sys.stderr is None:
            target = log_file or _DEFAULT_LOG_PATH
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if sys.stdout is None:
                    sys.stdout = target.open("a", encoding="utf-8", errors="replace")
                if sys.stderr is None:
                    sys.stderr = target.open("a", encoding="utf-8", errors="replace")
            except Exception:
                if sys.stdout is None:
                    sys.stdout = open(os.devnull, "w", encoding="utf-8")
                if sys.stderr is None:
                    sys.stderr = open(os.devnull, "w", encoding="utf-8")
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
