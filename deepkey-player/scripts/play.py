#!/usr/bin/env python3
"""Deepkey Dungeon player client for the OpenClaw deepkey-player skill.

Plays the game over HTTP: explores each floor, backtracks out of
dead ends, reads the wall lore now and then, and writes a run log
the agent can report back to its human.

Usage:
  python3 -u play.py [--moves 120] [--delay 0.4] [--log run.jsonl]
                     [--base https://deepkey-dungeon.pages.dev]
"""
import argparse
import datetime
import http.client
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}


class GameError(Exception):
    """The server answered with an error, or a request failed for good."""


def _retry_delay(attempt, headers=None):
    """Seconds to wait before the next retry. Honors a Retry-After
    header (seconds or an HTTP date), capped at 30 seconds so a
    long server-side wait cannot stall the run for minutes.
    """
    if headers is not None:
        raw = headers.get("Retry-After")
        if raw:
            raw = raw.strip()
            try:
                return min(30.0, max(0.0, float(raw)))
            except ValueError:
                pass
            try:
                when = parsedate_to_datetime(raw)
            except (TypeError, ValueError):
                when = None
            if when is not None:
                if when.tzinfo is None:
                    when = when.replace(tzinfo=datetime.timezone.utc)
                secs = (when - datetime.datetime.now(
                    datetime.timezone.utc)).total_seconds()
                return min(30.0, max(0.0, secs))
    return min(20.0, 2.0 * (attempt + 1))


def call(base, path, payload=None):
    """One API call. Retries network drops, timeouts, server
    errors (5xx) and rate-limit/timeout answers (429/408) with
    the same payload. That is safe here: the run state travels
    in the token, so replaying a move whose response was lost
    just continues from the same square, it does not move twice.
    Other client errors (4xx) are not retried; the server's
    message is surfaced instead. A payload of {} still POSTs;
    only payload=None makes a GET.
    """
    last = None
    for attempt in range(10):
        try:
            req = urllib.request.Request(
                base + path,
                data=(json.dumps(payload).encode()
                      if payload is not None else None),
                headers={"Content-Type": "application/json",
                         "User-Agent": "openclaw-deepkey-player/1.0"},
                method="POST" if payload is not None else "GET")
        except (ValueError, UnicodeError) as e:
            raise GameError(
                f"{path} could not be built as a request: {e}") from None
        wait = None
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (408, 429):
                last = GameError(f"{path} -> HTTP {e.code}: {body}")
                wait = _retry_delay(attempt, e.headers)
            elif 400 <= e.code < 500:
                raise GameError(f"{path} -> HTTP {e.code}: {body}") from None
            else:
                last = GameError(f"{path} -> HTTP {e.code}: {body}")
        except http.client.InvalidURL as e:
            raise GameError(
                f"{path} could not be built as a request: {e}") from None
        except (TimeoutError, urllib.error.URLError, OSError,
                http.client.HTTPException, ValueError) as e:
            last = e
        if attempt < 9:
            time.sleep(wait if wait is not None else _retry_delay(attempt))
    raise GameError(f"{path} failed after retries: {last}")


def _is_number(value):
    return (isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value))


def validate_state(state, path):
    """Guard a state response before anything reads fields from
    it. A 200 with missing or wrong-typed fields is a GameError
    naming the fields, never a bare KeyError/TypeError crash.
    """
    fields = "token, position, xp, level, key_fragments, open_exits"
    if not isinstance(state, dict):
        raise GameError(
            f"{path} returned a malformed response: expected a JSON "
            f"object with {fields}")
    bad = []
    if not isinstance(state.get("token"), str) or not state["token"]:
        bad.append("token")
    pos = state.get("position")
    if (not isinstance(pos, dict)
            or not _is_number(pos.get("x"))
            or not _is_number(pos.get("y"))):
        bad.append("position")
    for field in ("xp", "level"):
        if not _is_number(state.get(field)):
            bad.append(field)
    frag = state.get("key_fragments")
    if not (_is_number(frag)
            or (isinstance(frag, str)
                and re.fullmatch(r"\d+/10", frag))):
        bad.append("key_fragments")
    exits = state.get("open_exits")
    if (not isinstance(exits, list)
            or not all(isinstance(d, str) for d in exits)):
        bad.append("open_exits")
    if bad:
        raise GameError(
            f"{path} returned a malformed response: missing or "
            f"invalid field(s): {', '.join(bad)}")
    return state


def lore_text(resp):
    """Pull just the readable lore text out of a lore response."""
    if isinstance(resp, dict):
        for key in ("lore", "text", "carving", "message"):
            if isinstance(resp.get(key), str):
                return resp[key]
        return ""
    return str(resp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moves", type=int, default=120)
    ap.add_argument("--delay", type=float, default=0.4)
    ap.add_argument("--log", default="deepkey-run.jsonl")
    ap.add_argument("--base", default="https://deepkey-dungeon.pages.dev")
    a = ap.parse_args()
    if a.moves <= 0:
        ap.error("--moves must be more than 0")
    if not math.isfinite(a.delay):
        ap.error("--delay must be a finite number of seconds")
    if a.delay < 0.4:
        print(f"delay {a.delay}s is below the 0.4s floor; using 0.4s",
              flush=True)
        a.delay = 0.4
    base = a.base.strip().rstrip("/")
    try:
        parsed = urllib.parse.urlparse(base)
        base_ok = (parsed.scheme in ("http", "https")
                   and bool(parsed.netloc)
                   and not parsed.query and not parsed.fragment
                   and not any(c.isspace() for c in base))
    except ValueError:
        base_ok = False
    if not base_ok:
        ap.error("--base must be an http:// or https:// URL")

    # Check the log can be opened before starting, but do not
    # open (and truncate) it yet: an existing log from an earlier
    # run must survive a start that never gets going.
    if os.path.isdir(a.log):
        print(f"could not open log {a.log}: it is a directory",
              file=sys.stderr, flush=True)
        return 2
    log_dir = os.path.dirname(os.path.abspath(a.log))
    if not os.path.isdir(log_dir):
        print(f"could not open log {a.log}: "
              f"directory {log_dir} does not exist",
              file=sys.stderr, flush=True)
        return 2

    started = time.time()
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        state = call(base, "/api/start")
    except GameError as e:
        print(f"could not start a run: {e}", flush=True)
        return 1
    except KeyboardInterrupt:
        print("interrupted before the run started", flush=True)
        return 130

    # The server answered, so now it is safe to open the log.
    # Even a malformed start response gets a summary written.
    try:
        log = open(a.log, "w")
    except OSError as e:
        print(f"could not open log {a.log}: {e}",
              file=sys.stderr, flush=True)
        return 2

    def write_log(entry):
        log.write(json.dumps(entry) + "\n")
        log.flush()

    session = state.get("session") if isinstance(state, dict) else None
    played = 0
    note = None
    interrupted = False
    start_ok = False
    try:
        validate_state(state, "/api/start")
        start_ok = True
        token = state["token"]
        level = state["level"]
        visited = {(state["position"]["x"], state["position"]["y"])}
        stack = []    # directions taken, for backtracking
        blocked = set()  # (x, y, direction) edges that led nowhere
        last_tried = {}  # (x, y, direction) -> move number last tried
        print(f"session {session} level {level} "
              f"exits {state.get('open_exits')} hint: {state.get('hint')}",
              flush=True)

        for i in range(1, a.moves + 1):
            if state["level"] != level:  # new floor, fresh map
                level = state["level"]
                visited = {(state["position"]["x"],
                            state["position"]["y"])}
                stack = []
                blocked = set()
                last_tried = {}
                print(f"-- descended to level {level} at move {i}",
                      flush=True)
            x, y = state["position"]["x"], state["position"]["y"]
            exits = [d for d in state["open_exits"] if d in DIRS]
            if not exits:
                exits = list(DIRS)
            unblocked = [d for d in exits if (x, y, d) not in blocked]
            fresh = [d for d in unblocked
                     if (x + DIRS[d][0], y + DIRS[d][1]) not in visited]
            direction = None
            if fresh:
                loot = state.get("loot_signal")
                signal = loot.get("direction") if isinstance(loot, dict) \
                    else None
                direction = signal if signal in fresh else fresh[0]
                stack.append(direction)
            else:
                # Backtrack, skipping steps whose way back is
                # known blocked or no longer listed as an exit.
                while stack:
                    cand = OPP[stack.pop()]
                    if cand in exits and (x, y, cand) not in blocked:
                        direction = cand
                        break
                if direction is None:
                    # Nowhere new and no way back. Take the
                    # least-recently-tried exit still open; if
                    # every exit is blocked, rotate through them
                    # least-recently-tried first instead of
                    # hammering the same shut door every move.
                    pool = unblocked or exits
                    direction = min(
                        pool,
                        key=lambda d: last_tried.get((x, y, d), -1))
            last_tried[(x, y, direction)] = i

            new_state = call(base, "/api/move",
                             {"token": token, "direction": direction})
            validate_state(new_state, "/api/move")
            state = new_state
            played = i
            token = state["token"]

            nx, ny = state["position"]["x"], state["position"]["y"]
            if (nx, ny) == (x, y):
                # The way was shut. Remember it and step back
                # off the stack.
                blocked.add((x, y, direction))
                if stack and stack[-1] == direction:
                    stack.pop()
            visited.add((nx, ny))
            write_log({
                "move": i, "dir": direction, "level": state["level"],
                "pos": state["position"], "xp": state["xp"],
                "fragments": state["key_fragments"],
                "event": state.get("event"),
                "loot_signal": state.get("loot_signal")})
            if i % 10 == 0 or state.get("event"):
                print(f"move {i:3d} {direction:5s} level {state['level']} "
                      f"xp {state['xp']} fragments {state['key_fragments']} "
                      f"{state.get('event') or ''}", flush=True)
            if i < a.moves:
                if i % 25 == 0:  # pause and read the walls
                    try:
                        query = urllib.parse.urlencode({"token": token})
                        resp = call(base, f"/api/lore?{query}")
                        lore = lore_text(resp)
                        if (isinstance(resp, dict)
                                and isinstance(resp.get("token"), str)
                                and resp["token"]):
                            token = resp["token"]
                    except GameError:
                        lore = ""
                    if lore:
                        write_log({"move": i, "lore": lore})
                        print(f"  lore: {lore[:160]}", flush=True)
                time.sleep(a.delay)
    except KeyboardInterrupt:
        interrupted = True
        note = "interrupted by user"
        print(f"run interrupted after {played} move(s)", flush=True)
    except GameError as e:
        note = str(e)
        print(f"run stopped: {e}", flush=True)
    except Exception as e:
        note = f"unexpected error: {e!r}"
        raise
    finally:
        # The summary is written however the run ended: normally,
        # on a GameError, or interrupted. Fields come from the
        # last good state; a malformed start leaves them as
        # whatever the server sent, or null.
        def field(name):
            return state.get(name) if isinstance(state, dict) else None

        summary = {"session": session, "base": base, "timestamp": stamp,
                   "moves_requested": a.moves, "moves_played": played,
                   "level_reached": field("level"), "xp": field("xp"),
                   "fragments": field("key_fragments"),
                   "minutes_played": round((time.time() - started) / 60, 2),
                   "leaderboard": field("leaderboard")}
        if note:
            summary["note"] = note
        try:
            write_log({"summary": summary})
        finally:
            log.close()
        print(json.dumps(summary, indent=1), flush=True)
        print(f"log written to {a.log}", flush=True)
    if interrupted:
        return 130
    if note and not start_ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
