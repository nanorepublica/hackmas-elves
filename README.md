# Ye Olde Elf Thank-You Workshoppe

A gloriously tacky, very noisy workshop where AI elves turn your pile of odd Christmas presents into thank-you notes, while a grumpy foreman scores each one and throws the dull ones back at their heads.
It runs on a Fly.io Sprite and uses the OpenRouter, Box and AgentMail connectors, so no key ever touches the machine, and no letter is posted until a human seals the envelope.

Built for [Hack-mas](https://fly.io/hackmas/) 2026.

## How it works

1. Add a gift on the page, or load the made-up ones from `seed/gifts.json`.
2. Tap **Write it** for one letter, or **Wake the elves** for all of them, and turn the sound up. A writer elf drafts each letter, then the foreman scores it. A dull letter gets crumpled up and rewritten once.
3. Tap **Nice** to put the letter in an envelope. Address it to send a **real email** through AgentMail, or skip that and just keep it.
4. Tap **Naughty** to feed it to the shredder.
5. Every verdict is filed in Box, on the Nice list or the Naughty list.

Box and email are optional. Leave their settings blank and the elves carry on without them.

Every name and gift in the repo is invented.

## Change the elves

Edit the names, jobs, styles and ticker jokes in `elves.toml`, then restart the workshop.

## Run it on a Sprite

Follow [SETUP.md](SETUP.md).

## Run the tests

```bash
uv run python manage.py test
```
