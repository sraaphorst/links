"""The `links` command line. I/O lives here; everything it calls is pure or store-only."""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Sequence

from . import __version__, chrome, store
from .model import Link, dump_from_json, dump_to_json
from .resolve import Ambiguous, Found, NotFound, exact, resolve

EXIT_OK, EXIT_NOT_FOUND, EXIT_AMBIGUOUS, EXIT_ERROR = 0, 1, 2, 3


class CliError(Exception):
    pass


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="links",
        description="Open a saved link by keyword, in the right Chrome profile.",
        epilog="Examples:\n"
        "  links wellspring\n"
        "  links --user sraaphorst wellspring\n"
        "  links --add --user vorpal22 --url https://gist.github.com/sraaphorst gist gists\n"
        "  links --rm gist\n"
        "  links --dump links-dump.json\n"
        "  links --reset links-dump.json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("terms", nargs="*", metavar="KEYWORD", help="keyword(s) to open, add, remove, or filter by")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--add", action="store_true", help="add KEYWORD(s) for --url (merges if the url exists)")
    action.add_argument("--rm", action="store_true", help="remove the link that KEYWORD names (all its keywords)")
    action.add_argument("--list", action="store_true", help="list links, optionally filtered by KEYWORD(s)")
    action.add_argument("--profiles", action="store_true", help="list the Chrome profiles found on this machine")
    action.add_argument("--dump", metavar="FILE", help="write the database as JSON to FILE ('-' for stdout)")
    action.add_argument("--reset", metavar="FILE", help="replace the database with the JSON in FILE")
    p.add_argument("--url", help="url for --add")
    p.add_argument("--user", metavar="PROFILE", help="Chrome profile: stored with --add, or overrides when opening")
    p.add_argument("-n", "--dry-run", action="store_true", help="print the launch command instead of running it")
    p.add_argument("--version", action="version", version=f"links {__version__}")
    return p


# ---------- formatting (pure) ----------

def format_link(link: Link) -> str:
    profile = f"  [{link.profile}]" if link.profile else ""
    return f"{', '.join(link.keywords)}  ->  {link.url}{profile}"


def format_profile(p: chrome.Profile) -> str:
    email = f"  <{p.email}>" if p.email else ""
    return f"{p.name}  ({p.directory}){email}"


# ---------- profile handling ----------

def profile_map_path() -> Path:
    return store.default_home() / "profiles.json"


def unavailable_message(e: chrome.ProfilesUnavailable) -> str:
    fix = (
        "macOS is blocking access to Chrome's profile list. Either give your terminal app Full Disk Access\n"
        "  (System Settings > Privacy & Security > Full Disk Access, then quit and reopen the terminal),\n"
        if e.permission
        else f"Chrome's profile list could not be read ({e.detail}). Either fix that, or\n"
    )
    return (
        f"cannot read {e.path}.\n{fix}"
        f"  or map profile names to Chrome folders yourself in {profile_map_path()}, e.g.\n"
        '    {"vorpal22": "Profile 2", "sraaphorst": "Default"}\n'
        "  (open chrome://version in each profile; the last part of 'Profile Path' is the folder)"
    )


def available_profiles() -> tuple[tuple[chrome.Profile, ...], str | None]:
    """All known profiles (hand-written map first, then Chrome's Local State), and a problem, if any."""
    try:
        mapped = chrome.load_profile_map(profile_map_path())
    except ValueError as e:
        raise CliError(str(e)) from e
    try:
        return mapped + chrome.load_profiles(), None
    except chrome.ProfilesUnavailable as e:
        return mapped, unavailable_message(e)


def unknown_message(wanted: str, profiles: tuple[chrome.Profile, ...]) -> str:
    if not profiles:
        return f"no Chrome profiles found (looked in {chrome.local_state_path()}); set LINKS_LOCAL_STATE to override"
    return f"unknown Chrome profile '{wanted}'. Available: {', '.join(p.name for p in profiles)}"


def require_profile(wanted: str) -> chrome.Profile:
    profiles, problem = available_profiles()
    found = chrome.find_profile(profiles, wanted)
    if found is None:
        raise CliError(problem or unknown_message(wanted, profiles))
    return found


# ---------- commands ----------

def cmd_open(conn, args) -> int:
    match resolve(store.all_links(conn), args.terms):
        case Found(link):
            wanted = args.user or link.profile
            profile_dir = require_profile(wanted).directory if wanted else None
            argv = chrome.open_command(link.url, profile_dir)
            if args.dry_run:
                print(shlex.join(argv))
            else:
                subprocess.run(argv, check=True)
            return EXIT_OK
        case Ambiguous(candidates):
            print(f"'{' '.join(args.terms)}' matches {len(candidates)} links; be more specific:", file=sys.stderr)
            print("\n".join(f"  {format_link(l)}" for l in candidates), file=sys.stderr)
            return EXIT_AMBIGUOUS
        case NotFound(suggestions):
            hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
            print(f"no link for '{' '.join(args.terms)}'.{hint}", file=sys.stderr)
            return EXIT_NOT_FOUND


def cmd_add(conn, args) -> int:
    if not args.url:
        raise CliError("--add needs --url URL")
    if not args.terms:
        raise CliError("--add needs at least one KEYWORD")
    warning = None
    if args.user:
        # Catch typos before they are saved, but don't block saving when the profile list can't be read.
        profiles, problem = available_profiles()
        if chrome.find_profile(profiles, args.user) is None:
            if profiles and not problem:
                raise CliError(unknown_message(args.user, profiles))
            warning = f"links: warning: saved profile '{args.user}' without checking it: " + (
                problem or unknown_message(args.user, profiles)
            )
    try:
        link = store.add(conn, args.url, args.user, args.terms)
    except store.StoreError as e:
        raise CliError(str(e)) from e
    print(f"saved: {format_link(link)}")
    if warning:
        print(warning, file=sys.stderr)
    return EXIT_OK


def cmd_rm(conn, args) -> int:
    if len(args.terms) != 1:
        raise CliError("--rm needs exactly one KEYWORD (exact match)")
    link = exact(store.all_links(conn), args.terms[0])
    if link is None:
        print(f"no link has the keyword '{args.terms[0]}'", file=sys.stderr)
        return EXIT_NOT_FOUND
    store.remove(conn, link.url)
    print(f"removed: {format_link(link)}")
    return EXIT_OK


def cmd_list(conn, args) -> int:
    links = store.all_links(conn)
    if args.terms:
        match resolve(links, args.terms):
            case Found(link):
                links = (link,)
            case Ambiguous(candidates):
                links = candidates
            case NotFound():
                links = ()
    print("\n".join(map(format_link, links)) if links else "(no links)")
    return EXIT_OK


def cmd_profiles(_conn, _args) -> int:
    profiles, problem = available_profiles()
    if profiles:
        print("\n".join(map(format_profile, profiles)))
    if problem:
        print(f"links: {problem}", file=sys.stderr)
    elif not profiles:
        print(f"(no Chrome profiles found in {chrome.local_state_path()})")
    return EXIT_OK


def cmd_dump(conn, args) -> int:
    text = json.dumps(dump_to_json(store.all_links(conn)), indent=2) + "\n"
    if args.dump == "-":
        sys.stdout.write(text)
    else:
        Path(args.dump).write_text(text, encoding="utf-8")
        print(f"wrote {len(store.all_links(conn))} links to {args.dump}")
    return EXIT_OK


def cmd_reset(conn, args) -> int:
    try:
        links = dump_from_json(json.loads(Path(args.reset).read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:  # json.JSONDecodeError is a ValueError
        raise CliError(f"cannot read {args.reset}: {e}") from e
    print(f"database replaced with {store.replace_all(conn, links)} links from {args.reset}")
    return EXIT_OK


def pick_command(args):
    return (
        cmd_add if args.add
        else cmd_rm if args.rm
        else cmd_list if args.list
        else cmd_profiles if args.profiles
        else cmd_dump if args.dump
        else cmd_reset if args.reset
        else cmd_open if args.terms
        else None
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = pick_command(args)
    if command is None:
        parser.print_help()
        return EXIT_OK
    conn = store.connect(store.default_home() / "links.db")
    try:
        return command(conn, args)
    except CliError as e:
        print(f"links: {e}", file=sys.stderr)
        return EXIT_ERROR
    except subprocess.CalledProcessError as e:
        print(f"links: launching Chrome failed: {e}", file=sys.stderr)
        return EXIT_ERROR
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
