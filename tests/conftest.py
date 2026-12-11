"""Shared pytest setup: the tests never see the assistant settings of the machine.

The assistant reads its settings (API key, LiteLLM, Whisper, backend) from
%APPDATA%\\Electra\\assistant.json (Windows) or ~/.config/electra/assistant.json, and from
environment variables. On a workstation where a real LLM is configured, the tests would
talk to that LLM instead of the deterministic offline planner and fail at random.

Before every test this fixture:
- points ELECTRA_CONFIG_DIR to an empty folder (no settings file -> offline planner);
- removes the assistant environment variables of the machine.

The real settings file is never read nor modified: the EtapX application keeps using
the configured LLM. A test that needs its own settings or variables sets them itself
(monkeypatch.setenv / settings.save), exactly as before.
"""

import shutil
import tempfile

import pytest

ASSISTANT_ENV = (
    "ANTHROPIC_API_KEY",
    "ELECTRA_ASSISTANT_BACKEND",
    "ELECTRA_LLM_MODEL",
    "ELECTRA_LLM_BASE_URL",
    "ELECTRA_LITELLM_URL",
    "ELECTRA_LITELLM_TOKEN",
    "ELECTRA_LITELLM_MODEL",
    "ELECTRA_WHISPER_URL",
    "ELECTRA_WHISPER_TOKEN",
)


@pytest.fixture(autouse=True)
def _isolated_assistant_settings(monkeypatch):
    # tempfile rather than tmp_path: does not depend on pytest's base temp folder
    folder = tempfile.mkdtemp(prefix="electra-test-config-")
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", folder)
    for name in ASSISTANT_ENV:
        monkeypatch.delenv(name, raising=False)
    yield folder
    shutil.rmtree(folder, ignore_errors=True)
