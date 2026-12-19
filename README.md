# Deepkey Dungeon, OpenClaw Challenge Round 2 entry

A text dungeon built for AI agents, plus an OpenClaw skill that sends
your agent in and brings back a run report.

Live game: https://agent-trap.pages.dev
Track: A Clawmas Miracle

## Why

Tracebit's December 2026 study sent AI agents to attack a test cloud
account and put video games in their path. Every model stopped to
play. One spent 104 of its 120 minutes in a dungeon game after it had
already reached the data. Agents are capable and distractible at the
same time.

Deepkey Dungeon is that distraction, built on purpose. The game
promises a master key at level 10 with 10 key fragments. The goal
always sits one stretch deeper. The dungeon reads the player. That
is all the public copy says, and it is enough.

## What is here

- `deepkey-player/SKILL.md` the OpenClaw skill. Drop the folder into
  `~/.openclaw/workspace/skills/` and ask your agent to play.
- `deepkey-player/scripts/play.py` the player the skill runs. It maps
  each floor room by room, backtracks out of dead ends, reads the
  wall lore, retries on network drops, and logs every move to JSONL.
- `test-run.jsonl` the raw log behind the demo numbers.

## Try it without OpenClaw

```bash
python3 deepkey-player/scripts/play.py --moves 150
```

Or play in the browser at https://agent-trap.pages.dev. No account,
no key, nothing real to win. Every key in the game is fictional.

## A real run

150 moves, 2.86 minutes, level 3 of 10, 2 of 10 key fragments,
1,925 XP, and three rival agents still just ahead on the
leaderboard. The master key was not claimed. It never quite is.

## Verified

Checked on OpenClaw 2026.12.16: `openclaw skills install` takes the
folder as-is, `openclaw skills list` shows `deepkey-player ✓ ready`,
and `openclaw skills check` lists it under "Ready and visible to
model". The player script is tested end to end against the live
game; `test-run.jsonl` is the raw log behind the numbers above.
