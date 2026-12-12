from conftest import LOCAL_STATE

from links.chrome import find_profile, open_command, parse_profiles

PROFILES = parse_profiles(LOCAL_STATE)


def test_parse():
    assert [p.directory for p in PROFILES] == ["Default", "Profile 2"]


def test_find_by_name_email_and_directory():
    assert find_profile(PROFILES, "vorpal22").directory == "Profile 2"
    assert find_profile(PROFILES, "VORPAL22@example.com").directory == "Profile 2"
    assert find_profile(PROFILES, "sebastian").directory == "Default"
    assert find_profile(PROFILES, "profile 2").name == "vorpal22"
    assert find_profile(PROFILES, "nobody") is None


def test_mac_command_with_profile():
    assert open_command("https://x", "Profile 2", "darwin") == [
        "open", "-na", "Google Chrome", "--args", "--profile-directory=Profile 2", "https://x",
    ]


def test_mac_command_without_profile():
    assert open_command("https://x", None, "darwin") == ["open", "-a", "Google Chrome", "https://x"]


def test_linux_command():
    assert open_command("https://x", "Default", "linux") == ["google-chrome", "--profile-directory=Default", "https://x"]


def test_unreadable_local_state_raises(tmp_path, monkeypatch):
    import pathlib

    import pytest

    from links.chrome import ProfilesUnavailable, load_profiles

    def denied(*_a, **_k):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(pathlib.Path, "read_text", denied)
    with pytest.raises(ProfilesUnavailable) as e:
        load_profiles(tmp_path / "Local State")
    assert e.value.permission


def test_profile_map():
    from links.chrome import parse_profile_map

    assert find_profile(parse_profile_map({"vorpal22": "Profile 2"}), "vorpal22").directory == "Profile 2"
