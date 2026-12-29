from blindspot.connectors import CONNECTORS, load_private

SOURCE = '''
from .dummies import Dummy
from ..generate import DEFAULT_RATES

CONNECTOR = Dummy("my_agent", "silent", 0)
'''


def test_connectors_in_the_private_folder_are_found(tmp_path):
    (tmp_path / "connector_my_agent.py").write_text(SOURCE, encoding="utf-8")
    (tmp_path / "driver_my_agent.py").write_text("raise SystemExit('drivers are not loaded')", encoding="utf-8")
    assert list(load_private(tmp_path)) == ["my_agent"]


def test_no_private_folder_is_fine(tmp_path):
    assert load_private(tmp_path / "missing") == {}


def test_the_dummies_are_always_there():
    assert {"dummy_silent", "dummy_noisy", "dummy_one_gap"} <= set(CONNECTORS)
