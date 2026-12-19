from pathlib import Path

import pytest

from predictlabel.data.ingest import serve_directory
from predictlabel.features.extract import open_browser

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def site_url():
    server, base = serve_directory(FIXTURES)
    yield base
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with open_browser() as b:
        yield b


@pytest.fixture
def html():
    return lambda name: (FIXTURES / name).read_text(encoding="utf-8")
