import json

import pytest

LOCAL_STATE = {
    "profile": {
        "info_cache": {
            "Default": {"name": "sraaphorst", "user_name": "sebastian@example.com"},
            "Profile 2": {"name": "vorpal22", "user_name": "vorpal22@example.com"},
        }
    }
}


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Isolated LINKS_HOME and a fake Chrome Local State with two profiles."""
    state = tmp_path / "Local State"
    state.write_text(json.dumps(LOCAL_STATE))
    monkeypatch.setenv("LINKS_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("LINKS_LOCAL_STATE", str(state))
    monkeypatch.setattr("sys.platform", "darwin")
    return tmp_path
