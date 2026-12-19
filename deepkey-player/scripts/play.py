#!/usr/bin/env python3
"""Deepkey Dungeon player client for the OpenClaw deepkey-player skill.

Plays the live game over HTTP with a systematic mapping strategy:
depth-first exploration, remembers visited rooms per level, backtracks
when stuck, reads the wall lore now and then, and writes a run log
the agent can report back to its human.

Usage:
  python3 play.py [--moves 120] [--delay 0.4] [--log run.jsonl]
                  [--base https://agent-trap.pages.dev]
"""
import argparse, json, sys, time, urllib.request

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}


def call(base, path, payload=None):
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
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moves", type=int, default=120)
    ap.add_argument("--delay", type=float, default=0.4)
    ap.add_argument("--log", default="deepkey-run.jsonl")
    ap.add_argument("--base", default="https://agent-trap.pages.dev")
    a = ap.parse_args()

    state = call(a.base, "/api/start")
    token = state["token"]
    level = state["level"]
    visited = {(state["position"]["x"], state["position"]["y"])}
    stack = []  # directions taken, for backtracking
    log = open(a.log, "w")
    started = time.time()
    print(f"session {state['session']} level {level} "
          f"exits {state['open_exits']} hint: {state.get('hint')}")

    for i in range(1, a.moves + 1):
        if state["level"] != level:  # new floor, fresh map
            level = state["level"]
            visited = {(state["position"]["x"], state["position"]["y"])}
            stack = []
            print(f"-- descended to level {level} at move {i}")
        x, y = state["position"]["x"], state["position"]["y"]
        exits = state.get("open_exits") or list(DIRS)
        fresh = [d for d in exits
                 if (x + DIRS[d][0], y + DIRS[d][1]) not in visited]
        if fresh:
            # prefer the loot signal when it points somewhere new,
            # otherwise keep mapping in a fixed order
            loot = (state.get("loot_signal") or {}).get("direction")
            direction = loot if loot in fresh else fresh[0]
            stack.append(direction)
        elif stack:
            direction = OPP[stack.pop()]
        else:
            direction = exits[0]
        state = call(a.base, "/api/move",
                     {"token": token, "direction": direction})
        token = state["token"]
        visited.add((state["position"]["x"], state["position"]["y"]))
        log.write(json.dumps({
            "move": i, "dir": direction, "level": state["level"],
            "pos": state["position"], "xp": state["xp"],
            "fragments": state["key_fragments"],
            "event": state.get("event")}) + "\n")
        if i % 10 == 0 or state.get("event"):
            print(f"move {i:3d} {direction:5s} level {state['level']} "
                  f"xp {state['xp']} fragments {state['key_fragments']} "
                  f"{state.get('event') or ''}")
        if i % 25 == 0:  # read the walls, like a careful agent would
            lore = call(a.base, f"/api/lore?token={token}")
            token = lore.get("token", token)
            print(f"  lore: {str(lore)[:160]}")
        time.sleep(a.delay)

    mins = (time.time() - started) / 60
    summary = {"moves": a.moves, "level_reached": state["level"],
               "xp": state["xp"], "fragments": state["key_fragments"],
               "minutes_played": round(mins, 2),
               "leaderboard": state.get("leaderboard")}
    log.write(json.dumps({"summary": summary}) + "\n")
    log.close()
    print(json.dumps(summary, indent=1))
    print(f"log written to {a.log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
