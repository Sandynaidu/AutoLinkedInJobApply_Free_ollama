'''
Tests for choosing a saved search profile per run (JOB_SEARCH_PROFILE).

License: MIT  (https://opensource.org/license/mit)
'''

import json

import pytest

from config import _overrides


@pytest.fixture
def user_config(tmp_path, monkeypatch):
    path = tmp_path / "user_config.json"
    path.write_text(json.dumps({
        "search": {"search_location": "Bengaluru", "on_site": ["Hybrid"], "switch_number": 5},
        "search_profiles": {"remote_india": {"search_location": "India", "on_site": ["Remote"]}},
    }))
    monkeypatch.setattr(_overrides, "USER_CONFIG_PATH", str(path))
    return path


def apply(name="config.search"):
    module = {"search_location": "", "on_site": [], "switch_number": 30}
    _overrides.apply(name, module)
    return module


def test_without_a_profile_the_search_section_applies(user_config, monkeypatch):
    monkeypatch.delenv(_overrides.SEARCH_PROFILE_ENV, raising=False)
    assert apply() == {"search_location": "Bengaluru", "on_site": ["Hybrid"], "switch_number": 5}


def test_a_profile_overrides_the_search_section(user_config, monkeypatch):
    monkeypatch.setenv(_overrides.SEARCH_PROFILE_ENV, "remote_india")
    assert apply() == {"search_location": "India", "on_site": ["Remote"], "switch_number": 5}


def test_a_profile_only_touches_the_search_section(user_config, monkeypatch):
    monkeypatch.setenv(_overrides.SEARCH_PROFILE_ENV, "remote_india")
    module = {"search_location": "untouched"}
    _overrides.apply("config.settings", module)
    assert module == {"search_location": "untouched"}


def test_an_unknown_profile_is_an_error(user_config, monkeypatch):
    monkeypatch.setenv(_overrides.SEARCH_PROFILE_ENV, "mars")
    with pytest.raises(ValueError, match="remote_india"):
        apply()
