from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from .base import AgentRun, Connector, Flag, IdMap
from .dummies import Dummy

PRIVATE = Path(__file__).resolve().parents[2] / "private"


def load_private(folder: Path) -> dict[str, Connector]:
    """Connections to real agents live in private/, which is not in git, so nobody's project is named by our code.

    connector_<name>.py defines CONNECTOR. Its driver, driver_<name>.py, sits beside it and is never imported here.
    """
    found = {}
    for path in sorted(folder.glob("connector_*.py")):
        name = f"{__name__}.{path.stem}"  # so the file can use the same relative imports as this package
        spec = importlib.util.spec_from_file_location(name, path)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        found[module.CONNECTOR.name] = module.CONNECTOR
    return found


CONNECTORS: dict[str, Connector] = {c.name: c for c in (
    Dummy("dummy_silent", "silent", clean_flags=0),
    Dummy("dummy_noisy", "noisy", clean_flags=214),
    Dummy("dummy_one_gap", "one_gap", clean_flags=0),
)} | load_private(PRIVATE)

__all__ = ["CONNECTORS", "AgentRun", "Connector", "Flag", "IdMap", "load_private"]
