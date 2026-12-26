# Ye Olde Elf Thank-You Workshoppe

A gloriously tacky workshop where AI elves turn your pile of odd Christmas presents into thank-you notes, while a grumpy foreman throws the dull ones back.
It runs on a Fly.io Sprite, reaches its model through a Sprites connector so the key never touches the machine, and nothing is ready to post until a human taps "Nice".

Built for [Hack-mas](https://fly.io/hackmas/) 2026.

## How it works

1. Add a gift on the page, or load the made-up ones from `seed/gifts.json`.
2. Tap **Wake the elves**. A writer elf drafts each note, then the foreman inspects it. A dull draft goes back for one rewrite.
3. Tap **Nice** or **Naughty** on each note.
4. Nice notes land in the "Ready to post" pile. Nothing is actually posted.

Every name and gift in the repo is invented.

## Change the elves

Edit `elves.toml`, then restart the workshop.

## Run it on a Sprite

Follow [SETUP.md](SETUP.md).

## Run the tests

```bash
uv run python manage.py test
```
