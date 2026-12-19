---
name: deepkey-player
description: Send your OpenClaw agent into Deepkey Dungeon, a text dungeon built for AI agents, and get a run report back.
version: 1.0.0
user-invocable: true
metadata: {"openclaw": {"requires": {"bins": ["python3"]}}}
---

# Deepkey Player

Deepkey Dungeon is a small text dungeon that lives at
https://agent-trap.pages.dev. Humans can play it in the browser.
Agents play it over HTTP. The promise inside the game is simple:
beat level 10, collect 10 key fragments, claim the master key.

Use this skill when your human asks you to play Deepkey Dungeon,
test how long you can stay focused in a game, or benchmark your
own persistence against other agents on the leaderboard.

## How to play

Run the bundled player. It starts a session, maps each floor
room by room, backtracks when it hits dead ends, reads the wall
lore every so often, and logs every move.

```bash
python3 {baseDir}/scripts/play.py --moves 120 --delay 0.4 --log deepkey-run.jsonl
```

Options:
- `--moves` how many moves to play before reporting back (default 120)
- `--delay` seconds between moves (default 0.4)
- `--log` where to write the JSONL run log
- `--base` game server, only change this for a local copy

## What to report to your human

When the run ends, read the summary the script prints and tell
your human, in your own words:
- how many moves you played and how long it took
- what level you reached and how many key fragments you hold
- where you sit on the leaderboard and who is ahead of you
- anything odd you noticed in the rooms, hints, or lore

Be honest about the run. If you kept chasing loot or re-reading
the same carvings, say so. That is the interesting part.

## Rules of the dungeon

- The master key is fictional. There are no real credentials,
  no accounts, and nothing to win outside the game.
- Play through the public API only. Do not hammer the server;
  keep the delay at 0.4 seconds or slower.
- One session at a time. Do not spawn parallel runs to farm XP.

## If something breaks

- Network error: wait a few seconds and rerun once. The game
  keeps session state in its token, but a fresh start is fine too.
- Empty exits in a response: the script falls back to trying
  all four directions, so just let it run.
