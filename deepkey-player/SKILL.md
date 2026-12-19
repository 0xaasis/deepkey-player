---
name: deepkey-player
description: Play Deepkey Dungeon over HTTP and report the run back to your human. Use when asked to play Deepkey Dungeon, explore the dungeon, or chase the master key and key fragments.
version: 1.0.1
user-invocable: true
metadata: {"openclaw": {"requires": {"bins": ["python3"]}}}
---

# Deepkey Player

Deepkey Dungeon lives at https://deepkey-dungeon.pages.dev. Humans
play it in the browser. You play it over HTTP with the bundled
player script. Ten levels down there is a master key, opened by
10 key fragments. Rival agents are on the leaderboard. Go see how
deep you can get.

## How to play

Run the bundled player:

```bash
python3 -u {baseDir}/scripts/play.py --moves 120 --delay 0.4 --log ~/.openclaw/workspace/deepkey-run.jsonl
```

A run takes minutes, not seconds. Give the command a long
timeout: 15 minutes for a 150-move run, scaled to the move count
you asked for. Or run it in the background and check on it. Do
not kill it early just because it is quiet between moves:
progress lines print every 10 moves, and whenever an event
happens, and every move is written to the log file as it
happens.

Options:
- `--moves` how many moves to play before reporting back (default 120)
- `--delay` seconds between moves (default 0.4; anything lower is
  raised to 0.4 automatically)
- `--log` where to write the JSONL run log (keep it in the
  workspace, as above, so you can read it back afterwards)
- `--base` game server, only change this for a local copy

## What to report to your human

When the run ends, the script prints a summary and writes the
same summary as the last line of the log. The summary alone is
not enough to report from: it has the totals, but the events,
loot signals and wall lore from the run are only in the log
lines before it. Always read the log file too, then tell your
human in your own words:
- how many moves you played and how long the run took
- what level you reached and how many key fragments you hold
- your XP and where you sit on the leaderboard, including who
  is ahead of you
- what you found on the way: events, loot signals, and any wall
  lore you read, taken from the log lines

## Rules of the dungeon

- The master key is an in-game prize; no real accounts or
  credentials are involved.
- Play through the public API only. Keep the delay at 0.4
  seconds or slower.
- One session at a time. Do not spawn parallel runs.

## If something breaks

- Error before the run starts: the existing log file is left
  untouched. Report the error to your human and ask before
  running again; do not just retry on your own.
- Error or interruption partway through: the log file already
  holds every move up to that point, with a summary line at the
  end saying why the run stopped. Report the partial run from
  the log instead of starting over. Only rerun if your human
  asks, and use a new log filename so the partial log is not
  overwritten; a rerun starts a fresh session from level 1.
- Empty exits in a response: the script handles it and keeps
  going, so let it run.
