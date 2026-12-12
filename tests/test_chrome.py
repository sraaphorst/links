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
