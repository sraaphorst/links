"""Chrome profile discovery (via the "Local State" file) and launch-command construction.

Profiles are stored in the database by *friendly* name (e.g. "vorpal22"), not by Chrome's
directory name ("Profile 2"), so the database stays portable between machines. The friendly
name is mapped to a directory at open time.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

DEFAULT_MAC_APP = "Google Chrome"
DEFAULT_LINUX_BIN = "google-chrome"


@dataclass(frozen=True)
class Profile:
    directory: str  # e.g. "Default", "Profile 2"
    name: str  # the name shown in Chrome's profile picker
    email: str  # signed-in Google account, may be ""

    def aliases(self) -> frozenset[str]:
        """Every name this profile answers to, lower-cased."""
        local = self.email.split("@", 1)[0]
        return frozenset(a.lower() for a in (self.directory, self.name, self.email, local) if a)


def local_state_path(platform: str | None = None) -> Path:
    platform = platform or sys.platform
    override = os.environ.get("LINKS_LOCAL_STATE")
    if override:
        return Path(override).expanduser()
    home = Path.home()
    if platform == "darwin":
        return home / "Library/Application Support/Google/Chrome/Local State"
    if platform.startswith("win"):
        return Path(os.environ.get("LOCALAPPDATA", home)) / "Google/Chrome/User Data/Local State"
    return home / ".config/google-chrome/Local State"


def parse_profiles(local_state: Mapping[str, Any]) -> tuple[Profile, ...]:
    cache = local_state.get("profile", {}).get("info_cache", {})
    return tuple(
        Profile(directory=d, name=str(info.get("name", "")), email=str(info.get("user_name", "")))
        for d, info in sorted(cache.items())
    )


def load_profiles(path: Path | None = None) -> tuple[Profile, ...]:
    path = path or local_state_path()
    try:
        return parse_profiles(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return ()


def find_profile(profiles: Iterable[Profile], wanted: str) -> Profile | None:
    """Match on picker name, email, email local part, or directory (case-insensitive).

    Picker names win over the other aliases if two profiles would both match.
    """
    w = wanted.strip().lower()
    profiles = tuple(profiles)
    by_name = (p for p in profiles if p.name.lower() == w)
    by_alias = (p for p in profiles if w in p.aliases())
    return next(by_name, None) or next(by_alias, None)


def open_command(url: str, profile_dir: str | None, platform: str | None = None) -> list[str]:
    """The argv that opens `url` in Chrome, in `profile_dir` if given."""
    platform = platform or sys.platform
    profile_args = [f"--profile-directory={profile_dir}"] if profile_dir else []
    if platform == "darwin":
        app = os.environ.get("LINKS_CHROME_APP", DEFAULT_MAC_APP)
        # -n is required: without it, `open` drops --args when Chrome is already running.
        return ["open", "-na", app, "--args", *profile_args, url] if profile_args else ["open", "-a", app, url]
    return [os.environ.get("LINKS_CHROME_BIN", DEFAULT_LINUX_BIN), *profile_args, url]
