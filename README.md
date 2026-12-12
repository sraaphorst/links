# links

`links` is a minimalist command-line bookmark launcher. Type a keyword, and it opens the
saved URL in the right Chrome profile.

```console
$ links wellspring     # opens wellspringmeds.com in the vorpal22 profile
$ links lop            # unique prefix of "loperamide" is enough
```

No dependencies beyond the Python standard library (3.10+).

## Install

```console
$ pipx install git+https://github.com/sraaphorst/links    # or, from a clone:
$ pip install -e .
```

## Usage

| Command | What it does |
| --- | --- |
| `links KEYWORD...` | Open the matching link in its saved profile |
| `links --user PROFILE KEYWORD` | Open it in a different profile this once |
| `links --add --user PROFILE --url URL KEYWORD...` | Save a link (adds keywords if the URL already exists) |
| `links --rm KEYWORD` | Remove the link that has this exact keyword, with all its keywords |
| `links --list [KEYWORD...]` | List all links, or the ones that match |
| `links --profiles` | List the Chrome profiles on this machine |
| `links --dump FILE` | Write the database as JSON (`-` for stdout) |
| `links --reset FILE` | Replace the whole database with a JSON dump |
| `links -n ...` | Dry run: print the launch command instead of running it |

### Matching

Each keyword you type is matched against saved keywords, case-insensitively, using the first rule
that finds anything: exact match, then prefix, then substring. With several keywords, a link must
match all of them. If more than one link matches, `links` lists them and opens nothing. If none
match, it suggests close spellings. `--rm` only accepts an exact keyword.

Each keyword belongs to one link. Adding a keyword that another link already uses is an error.

### Profiles

Profiles are saved by friendly name (`vorpal22`), not by Chrome's folder name (`Profile 2`),
so a dump works on another machine. At open time the name is looked up in Chrome's `Local State`
file and can be the name shown in Chrome's profile picker, the signed-in email, the part of the
email before `@`, or the folder name. Run `links --profiles` to see what is available. A link
saved without `--user` opens in Chrome's last-used profile.

If Chrome's `Local State` can't be read, `--add` still saves the link with a warning, and opening
explains how to fix it.

#### macOS: "Operation not permitted"

macOS privacy protection can block terminals from reading Chrome's data folder. Two fixes:

1. Give your terminal app Full Disk Access: System Settings > Privacy & Security > Full Disk Access,
   add Terminal (or iTerm, Ghostty, ...), then quit and reopen it.
2. Or skip `Local State` and write `~/.links/profiles.json` yourself:

   ```json
   {"vorpal22": "Profile 2", "sraaphorst": "Default"}
   ```

   To find a profile's folder, open `chrome://version` in that profile: the last part of
   "Profile Path" is the folder name. Names in this file are checked before `Local State`.

On macOS opening a link runs:

```console
open -na "Google Chrome" --args --profile-directory="Profile 2" URL
```

## Files and environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `LINKS_HOME` | `~/.links` | Folder holding `links.db` and the optional `profiles.json` |
| `LINKS_LOCAL_STATE` | Chrome's `Local State` for your OS | Where to read profiles from |
| `LINKS_CHROME_APP` | `Google Chrome` | macOS app name (e.g. `Google Chrome Beta`) |
| `LINKS_CHROME_BIN` | `google-chrome` | Chrome binary on Linux |

## Dump format

```json
{
  "version": 1,
  "links": [
    {"url": "https://wellspringmeds.com/", "profile": "vorpal22", "keywords": ["wellspring"]}
  ]
}
```

## Development

```console
$ pip install -e '.[dev]'
$ pytest
```

## Roadmap

1. Core CLI (this release)
2. `links doctor` to check for broken links; `links --local term|finder` for folders
3. Chrome extension to add and edit keywords for the current page (via native messaging)
4. `links push` / `links pull` sync through a private git repo of the JSON dump
