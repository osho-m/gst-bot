import pytest

from fake_taxmodel.transport import FAKE_HOST

pytest_plugins = ["fake_taxmodel.pytest_plugin"]


@pytest.fixture(autouse=True)
def use_in_process_provider(settings, monkeypatch):
    """Keep the demo server URL out of tests, even in the same shell."""
    monkeypatch.setitem(settings.TAXMODEL, "BASE_URL", f"http://{FAKE_HOST}")
