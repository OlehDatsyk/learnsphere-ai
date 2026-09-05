"""
Pytest configuration. Forces an isolated temporary SQLite database (never
the developer's real learnsphere.db) and ensures no AI keys leak in from
the environment, so the default test run exercises the "no AI configured"
path unless a test explicitly monkeypatches keys in.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

import app as app_module


@pytest.fixture(scope="session")
def client():
    with TestClient(app_module.app) as c:
        yield c
