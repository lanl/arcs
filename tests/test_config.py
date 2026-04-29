"""Tests for typed config payloads and Settings."""

from __future__ import annotations

import os
from unittest import mock

from arcs.config import Settings
from arcs.core.config import Config, Message


def test_config_accepts_camel_case_aliases() -> None:
    c = Config(
        collection="x",
        startMessage="do a thing",
        userTimeout=5000,
        reiterations=2,
        system="small",
        toggled=[True, False, False],
        save=False,
        reqs="",
    )
    assert c.start_message == "do a thing"
    assert c.user_timeout == 5000
    assert c.system == "small"


def test_message_round_trip() -> None:
    msg = Message(id=1, input="hello", history=[], iterations=0, time=0, tokens_generated=0)
    payload = msg.model_dump()
    assert payload["id"] == 1
    assert payload["artifacts"] is None


def test_settings_load_from_env() -> None:
    env = {
        "ARCS_LLM_PROVIDER": "local",
        "ARCS_LOCAL_BASE_URL": "https://example.com/v1",
        "ARCS_PORT": "9000",
        "ARCS_CORS_ORIGINS": "http://a, http://b",
    }
    with mock.patch.dict(os.environ, env, clear=False):
        s = Settings.load()
    assert s.llm_provider == "local"
    assert s.local_base_url == "https://example.com/v1"
    assert s.port == 9000
    assert s.cors_origins == ["http://a", "http://b"]
