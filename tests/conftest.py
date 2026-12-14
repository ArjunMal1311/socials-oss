import os
import sys

import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


@pytest.fixture(autouse=True)
def _live_step_in_tmp(tmp_path_factory, monkeypatch):
    """The runner and discovery write tmp/overnight/live.json for the tray; a test must never touch the real one."""
    monkeypatch.setenv("OVERNIGHT_NIGHTS", str(tmp_path_factory.mktemp("nights")))


@pytest.fixture(autouse=True)
def _cost_ledger_in_tmp(tmp_path_factory, monkeypatch):
    """Model calls in tests record their cost; keep that out of the real data/costs."""
    monkeypatch.setenv("SOCIALS_COSTS_DIR", str(tmp_path_factory.mktemp("costs")))
