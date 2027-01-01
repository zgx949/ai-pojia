"""Read public GitHub Release metadata. Never downloads or executes an update."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from queue import Empty, Queue
import re
import socket
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from .profiles import ROOT
else:
    from profiles import ROOT

REPOSITORY = "zgx949/ai-pojia"
RELEASES_URL = "https://github.com/" + REPOSITORY + "/releases"
API_URL = "https://api.github.com/repos/" + REPOSITORY + "/releases/latest"
MAX_BYTES = 1_048_576
TIMEOUT = 6
INTERVAL_MS = 6 * 60 * 60 * 1000
VERSION = re.compile(r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?\Z")


class UpdateError(ValueError):
    pass


def version_key(value):
    """SemVer ordering, including numeric prereleases; build metadata is ignored."""
    match = VERSION.fullmatch(value) if isinstance(value, str) and len(value) <= 120 else None
    if not match:
        raise UpdateError("invalid_version")
    major, minor, patch, prerelease, build = match.groups()
    identifiers = []
    for part in (prerelease, build):
        if part is not None and any(not segment for segment in part.split(".")):
            raise UpdateError("invalid_version")
    if prerelease:
        for item in prerelease.split("."):
            if item.isdigit():
                if len(item) > 1 and item.startswith("0"):
                    raise UpdateError("invalid_version")
                identifiers.append((0, int(item)))
            else:
                identifiers.append((1, item))
    return (int(major), int(minor), int(patch), int(prerelease is None), tuple(identifiers))


def release_url(tag):
    version_key(tag)
    return RELEASES_URL + "/tag/" + quote(tag, safe="")


def parse_release(data, current):
    current_key = version_key(current)
    if not isinstance(data, dict) or data.get("draft") is not False or data.get("prerelease") is not False:
        raise UpdateError("invalid_release")
    tag = data.get("tag_name")
    latest_key = version_key(tag)
    if latest_key[3] != 1:
        raise UpdateError("invalid_release")
    # Never open a URL supplied by remote Markdown or a response from another repo.
    supplied = data.get("html_url")
    if not isinstance(supplied, str):
        raise UpdateError("invalid_release")
    url = urlsplit(supplied)
    if (url.scheme != "https" or url.netloc != "github.com" or url.query or url.fragment
            or unquote(url.path) != "/" + REPOSITORY + "/releases/tag/" + tag):
        raise UpdateError("invalid_release")
    body = data.get("body")
    if body is None:
        body = ""
    if not isinstance(body, str):
        raise UpdateError("invalid_release")
    name, published = data.get("name"), data.get("published_at")
    name = tag if name is None else name
    published = "" if published is None else published
    if not isinstance(name, str) or not isinstance(published, str):
        raise UpdateError("invalid_release")
    state = "update_available" if latest_key > current_key else "up_to_date" if latest_key == current_key else "ahead"
    def safe_text(text):
        return text.replace("\x00", "").encode("utf-8", errors="replace").decode("utf-8")
    return {"status": state, "current_version": current, "latest_version": tag,
            "update_available": latest_key > current_key, "release_name": safe_text(name or tag)[:300],
            "published_at": safe_text(published)[:80], "release_url": release_url(tag),
            "release_notes": safe_text(body)[:100_000], "error_kind": None}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise UpdateError("redirect_refused")


def fetch_release():
    request = Request(API_URL, headers={"Accept": "application/vnd.github+json",
                                        "User-Agent": "ai-pojia-release-check",
                                        "X-GitHub-Api-Version": "2026-03-10"})
    # TLS certificate verification is supplied by urllib's default HTTPS handler.
    # No tokens, client settings, prompt text, or files are included in this GET.
    with build_opener(NoRedirect()).open(request, timeout=TIMEOUT) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise UpdateError("response_too_large")
    return json.loads(raw.decode("utf-8"))


def check_latest(current, fetcher=None):
    result = {"status": "unavailable", "current_version": current, "latest_version": None,
              "update_available": None, "release_notes": "", "release_url": RELEASES_URL,
              "error_kind": None}
    try:
        result.update(parse_release((fetcher or fetch_release)(), current))
    except HTTPError as error:
        kind = "rate_limited" if error.code in (403, 429) else "no_release" if error.code == 404 else "http_error"
        result.update(error_kind=kind, http_status=error.code,
                      status="no_release" if error.code == 404 else "unavailable")
    except (TimeoutError, socket.timeout):
        result["error_kind"] = "timeout"
    except (URLError, OSError):
        result["error_kind"] = "network_error"
    except (UpdateError, ValueError, TypeError, OverflowError, RecursionError):
        result["error_kind"] = "invalid_response"
    result["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return result


class BackgroundCheck:
    """Worker communicates through a queue; it never calls Tk from its thread."""
    def __init__(self, fetcher=None):
        self.fetcher = fetcher
        self.running = False
        self.results = Queue()

    def start(self, current):
        if self.running:
            return False
        self.running = True
        def worker():
            try:
                result = check_latest(current, self.fetcher)
            except Exception:
                # A broken transport must never leave the UI permanently busy.
                result = check_latest(current, lambda: (_ for _ in ()).throw(OSError()))
            self.results.put(result)
        Thread(target=worker, daemon=True, name="ai-pojia-release-check").start()
        return True

    def poll(self):
        try:
            result = self.results.get_nowait()
        except Empty:
            return None
        self.running = False
        return result


def local_notes():
    # Packaged data, not a shell command and not remote HTML.
    return (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("check", "notes"), nargs="?", default="check")
    cli.add_argument("--release-json", type=Path, help="Offline fixture file for reproducible verification; no network")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args(argv)
    current = json.loads((ROOT / "plugin.json").read_bytes())["version"]
    if args.action == "notes":
        result = {"status": "local_notes", "current_version": current, "release_notes": local_notes()}
    else:
        fetcher = None
        if args.release_json:
            def fetcher():
                try:
                    if args.release_json.stat().st_size > MAX_BYTES:
                        raise UpdateError("response_too_large")
                    return json.loads(args.release_json.read_bytes())
                except OSError:
                    # A missing, unreadable or non-file local fixture is invalid
                    # input, not a network failure; never report it as one.
                    raise UpdateError("invalid_response") from None
        result = check_latest(current, fetcher)
    print(json.dumps(result, ensure_ascii=args.json, indent=2))
    return 1 if result["status"] in ("unavailable", "no_release") else 0


if __name__ == "__main__":
    raise SystemExit(main())
