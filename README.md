# ShopKart's reply bot: a gate on every pull request

A class repository for AIENG-204, Session 3. Everything in it is made up for class: ShopKart, its customers and orders.

- `prompts/reply.md` is the bot's prompt. A change to it is a pull request.
- `cases.jsonl` holds the eval cases; `shop.py` holds the four code checks.
- `recorded/bot/` holds the bot's replies, recorded once for each prompt version and named by its version.
- `gate.py` scores both prompts' recorded replies and decides: pass, warn or block. A block ends with exit code 1.
- `.github/workflows/gate.yml` runs the gate on every pull request, so a block turns the pull request's check red.

Run the gate on your laptop: `python gate.py prompts/reply.md prompts/reply.md`, or on a branch,
`python gate.py main:prompts/reply.md prompts/reply.md`. Then `echo $?` shows the exit code.
