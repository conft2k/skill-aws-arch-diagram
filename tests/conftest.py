"""Tests listed in v11_type_tests.txt run with the v1.1 text sizes (see legacy_type.py)."""
from pathlib import Path

import pytest

V11 = {line.strip() for line in (Path(__file__).parent / "v11_type_tests.txt").read_text(encoding="utf-8").splitlines()
       if line.strip() and not line.startswith("#")}


def pytest_configure(config):
    config.addinivalue_line("markers", "v11_type: the test's scenario was built with the v1.1 text sizes")


def pytest_collection_modifyitems(items):
    for item in items:
        if item.nodeid.split("[")[0] in V11:
            item.add_marker("v11_type")


@pytest.fixture(autouse=True)
def _v11_type_listed(request):
    if request.node.get_closest_marker("v11_type"):
        import legacy_type      # here, not at collection: it loads the engine and with it the icon bundle
        with legacy_type.scope():
            yield
    else:
        yield
