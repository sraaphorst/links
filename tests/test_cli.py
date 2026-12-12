import json

import pytest

from links.cli import EXIT_AMBIGUOUS, EXIT_ERROR, EXIT_NOT_FOUND, EXIT_OK, main

WELL = "https://wellspringmeds.com/"
LOPE = "https://wellspringmeds.com/products/anti-diarrheal-caplets-200-count"


@pytest.fixture
def seeded(env):
    assert main(["--add", "--user", "vorpal22", "--url", WELL, "wellspring"]) == EXIT_OK
    assert main(["--add", "--user", "vorpal22", "--url", LOPE, "loperamide", "digestion", "stomach"]) == EXIT_OK
    assert main(["--add", "--user", "sraaphorst", "--url", "https://amiami.com/", "amiami"]) == EXIT_OK
    return env


def last_line(capsys):
    return capsys.readouterr().out.strip().splitlines()[-1]


def test_open_uses_stored_profile(seeded, capsys):
    assert main(["-n", "loperamide"]) == EXIT_OK
    assert last_line(capsys) == f"open -na 'Google Chrome' --args '--profile-directory=Profile 2' {LOPE}"


def test_user_overrides_profile(seeded, capsys):
    assert main(["-n", "--user", "sraaphorst", "wellspring"]) == EXIT_OK
    assert "--profile-directory=Default" in last_line(capsys)


def test_open_runs_subprocess(seeded, monkeypatch):
    calls = []
    monkeypatch.setattr("subprocess.run", lambda argv, check: calls.append(argv))
    assert main(["amiami"]) == EXIT_OK
    assert calls == [["open", "-na", "Google Chrome", "--args", "--profile-directory=Default", "https://amiami.com/"]]


def test_ambiguous_and_not_found(seeded, capsys):
    assert main(["-n", "i"]) == EXIT_AMBIGUOUS  # no prefix hit; substring of several keywords
    assert "matches 3 links" in capsys.readouterr().err
    assert main(["-n", "wellsprng"]) == EXIT_NOT_FOUND
    assert "Did you mean: wellspring" in capsys.readouterr().err


def test_add_rejects_unknown_profile(env, capsys):
    assert main(["--add", "--user", "nobody", "--url", "https://x", "x"]) == EXIT_ERROR
    assert "unknown Chrome profile 'nobody'" in capsys.readouterr().err


def test_add_requires_url(env):
    assert main(["--add", "x"]) == EXIT_ERROR


def test_rm_is_exact(seeded, capsys):
    assert main(["--rm", "lop"]) == EXIT_NOT_FOUND
    assert main(["--rm", "stomach"]) == EXIT_OK
    capsys.readouterr()
    main(["--list"])
    out = capsys.readouterr().out
    assert "loperamide" not in out and "wellspring" in out


def test_dump_and_reset_round_trip(seeded, tmp_path, capsys):
    dump = tmp_path / "dump.json"
    assert main(["--dump", str(dump)]) == EXIT_OK
    data = json.loads(dump.read_text())
    assert data["version"] == 1 and len(data["links"]) == 3
    assert main(["--rm", "amiami"]) == EXIT_OK
    assert main(["--reset", str(dump)]) == EXIT_OK
    capsys.readouterr()
    assert main(["--dump", "-"]) == EXIT_OK
    assert json.loads(capsys.readouterr().out) == data


def test_reset_rejects_bad_file(env, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"version": 1, "links": [{"url": "a", "keywords": ["k"]}, {"url": "b", "keywords": ["k"]}]}')
    assert main(["--reset", str(bad)]) == EXIT_ERROR


def test_profiles_listing(env, capsys):
    assert main(["--profiles"]) == EXIT_OK
    assert "vorpal22  (Profile 2)" in capsys.readouterr().out
