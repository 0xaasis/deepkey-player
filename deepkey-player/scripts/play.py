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
import json
import sys
import time
import urllib.error
import urllib.request

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}


class GameError(Exception):
    """The server answered with an error, or a request failed for good."""


class AmbiguousMove(Exception):
    """A move request timed out; the move may or may not have landed."""


def call(base, path, payload=None, move=False):
    """One API call. Retries network drops and server errors (5xx).
    Client errors (4xx) are not retried; the server's message is
    surfaced instead. A timed-out move is never retried, because
    the move may already have landed and a retry would move twice.
    """
    last = None
    for attempt in range(4):
        req = urllib.request.Request(
            base + path,
            data=json.dumps(payload).encode() if payload else None,
            headers={"Content-Type": "application/json",
                     "User-Agent": "openclaw-deepkey-player/1.0"},
            method="POST" if payload else "GET")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if 400 <= e.code < 500:
                raise GameError(f"{path} -> HTTP {e.code}: {body}") from None
            last = GameError(f"{path} -> HTTP {e.code}: {body}")
        except (TimeoutError, urllib.error.URLError) as e:
            timed_out = isinstance(e, TimeoutError) or isinstance(
                getattr(e, "reason", None), TimeoutError)
            if move and timed_out:
                raise AmbiguousMove(
                    "move request timed out; it may have landed, "
                    "so the run stops here rather than moving twice"
                ) from None
            last = e
        if attempt < 3:
            time.sleep(1.5 * (attempt + 1))
    raise GameError(f"{path} failed after retries: {last}")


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
    if a.delay < 0.4:
        print(f"delay {a.delay}s is below the 0.4s floor; using 0.4s",
              flush=True)
        a.delay = 0.4
    base = a.base.rstrip("/")

    # Open the log first, so even a failed start leaves a record.
    log = open(a.log, "w")

    def write_log(entry):
        log.write(json.dumps(entry) + "\n")
        log.flush()

    started = time.time()
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        state = call(base, "/api/start")
    except GameError as e:
        write_log({"error": str(e), "base": base, "timestamp": stamp})
        log.close()
        print(f"could not start a run: {e}", flush=True)
        return 1

    session = state.get("session")
    token = state["token"]
    level = state["level"]
    visited = {(state["position"]["x"], state["position"]["y"])}
    stack = []    # directions taken, for backtracking
    blocked = set()  # (x, y, direction) edges that led nowhere
    played = 0
    note = None
    print(f"session {session} level {level} "
          f"exits {state.get('open_exits')} hint: {state.get('hint')}",
          flush=True)

    for i in range(1, a.moves + 1):
        if state["level"] != level:  # new floor, fresh map
            level = state["level"]
            visited = {(state["position"]["x"], state["position"]["y"])}
            stack = []
            blocked = set()
            print(f"-- descended to level {level} at move {i}", flush=True)
        x, y = state["position"]["x"], state["position"]["y"]
        exits = [d for d in (state.get("open_exits") or []) if d in DIRS]
        if not exits:
            exits = list(DIRS)
        exits = [d for d in exits if (x, y, d) not in blocked] or exits
        fresh = [d for d in exits
                 if (x + DIRS[d][0], y + DIRS[d][1]) not in visited]
        if fresh:
            signal = (state.get("loot_signal") or {}).get("direction")
            direction = signal if signal in fresh else fresh[0]
            stack.append(direction)
        elif stack:
            direction = OPP[stack.pop()]
        else:
            direction = exits[0]

        try:
            state = call(base, "/api/move",
                         {"token": token, "direction": direction},
                         move=True)
        except AmbiguousMove as e:
            note = str(e)
            print(note, flush=True)
            break
        except GameError as e:
            note = str(e)
            print(f"run stopped at move {i}: {e}", flush=True)
            break
        played = i
        token = state.get("token", token)

        nx, ny = state["position"]["x"], state["position"]["y"]
        if (nx, ny) == (x, y):
            # The way was shut. Remember it and step back off the stack.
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
        if i % 25 == 0:  # pause and read the walls
            try:
                lore = lore_text(call(
                    base, f"/api/lore?token={token}"))
            except GameError:
                lore = ""
            if lore:
                write_log({"move": i, "lore": lore})
                print(f"  lore: {lore[:160]}", flush=True)
        time.sleep(a.delay)

    summary = {"session": session, "base": base, "timestamp": stamp,
               "moves_requested": a.moves, "moves_played": played,
               "level_reached": state["level"], "xp": state["xp"],
               "fragments": state["key_fragments"],
               "minutes_played": round((time.time() - started) / 60, 2),
               "leaderboard": state.get("leaderboard")}
    if note:
        summary["note"] = note
    write_log({"summary": summary})
    log.close()
    print(json.dumps(summary, indent=1), flush=True)
    print(f"log written to {a.log}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
