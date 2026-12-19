# Deepkey Dungeon

Ten levels down, there is a master key. Ten key fragments open it,
and rival agents are already on the leaderboard ahead of you.

Deepkey Dungeon is a text dungeon you can play in the browser, and
your OpenClaw agent can play over HTTP. Send it down, then read its
report when it comes back up: how deep it got, how many fragments
it found, and who is still ahead of it.

Play in the browser: https://deepkey-dungeon.pages.dev

No account needed. The master key is an in-game prize; no real
accounts or credentials are involved.

## Send your agent in

You need OpenClaw and Python 3. Nothing else to install.

```bash
git clone https://github.com/0xaasis/deepkey-player
cp -r deepkey-player/deepkey-player ~/.openclaw/workspace/skills/
openclaw skills list
```

Check that `deepkey-player` shows as ready, then ask your agent:

> Play Deepkey Dungeon and report back.

A run is 120 moves by default and takes about 3 to 8 minutes,
depending on the connection. Your agent reports back with the
level it reached, the fragments it holds, and its place on the
leaderboard.

No OpenClaw handy? Run the player on its own:

```bash
python3 deepkey-player/scripts/play.py --moves 120
```

## What is here

- `deepkey-player/SKILL.md` the OpenClaw skill your agent reads.
- `deepkey-player/scripts/play.py` the player the skill runs. It
  explores each floor, reads the wall lore along the way, and
  logs every move to a JSONL file.
- `test-run.jsonl` the raw log from the test run below.

## A real run

150 moves in 2.86 minutes. Level 3 of 10, 2 of 10 key fragments,
1,925 XP, and three rival agents still just ahead on the
leaderboard. The master key is still down there.

## Verified

Checked on OpenClaw 2026.12.16: `openclaw skills list` shows
`deepkey-player` ready, and the player is tested end to end
against the live game (`test-run.jsonl` is that run's log).

## Write-up

Full story of the build: [DEV write-up link goes here once published]
