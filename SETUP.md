# Setup

Do the parts in order. Each one ends with a test.
Run commands on your Mac unless a step says "in the Sprite".
Replace `my-org` with your Fly organization's slug.

## 1. Create the Sprite

1. Install [flyctl](https://fly.io/docs/flyctl/install/), v0.5.34 or later. Check with `fly version`.
2. Log in:
   ```bash
   fly auth login
   ```
3. Find your organization's slug:
   ```bash
   fly orgs list
   ```
4. Create the Sprite:
   ```bash
   fly sprites create -o my-org elves --skip-console
   ```
5. Cap what it can cost at $4 a month:
   ```bash
   fly sprites spend-limit set -o my-org elves 4
   ```

**Test:** this shows the Sprite and its status.

```bash
fly sprites info -o my-org elves
```

## 2. Make a capped OpenRouter key

1. In OpenRouter, add a small amount of credit.
2. Pick one cheap chat model. Copy its exact ID, such as `maker/model-name`.
3. Create an API key called `hackmas-elves` with a $5 credit limit that never resets.
4. Create a guardrail that allows only that model, and assign it to the key.
5. Keep the key on screen for part 3. Do not paste it into the Sprite, the repo or a chat.

**Test:** the key's page shows the $5 limit, and the guardrail lists one model.

## 3. Add the OpenRouter connector

1. In the Fly dashboard, open your organization, then **Connectors**.
2. Click **Add connection** and pick **OpenRouter**.
3. Choose to bring your own key, and paste it in.
4. Under **Access Configuration**, set **Name Prefix** to `elves`. Leave **Allow all sprites** off.
5. Check that `elves` appears under **Authorized Sprites**, then save.

**Test:** this shows `"match": "connected"`. Leave the output on screen for part 4.

```bash
fly sprites connectors find openrouter -o my-org -s elves --json
```

## 4. Install the workshop

1. Open a shell in the Sprite:
   ```bash
   fly sprites console -o my-org -s elves
   ```
2. In the Sprite, install uv if it is missing:
   ```bash
   command -v uv || curl -LsSf https://astral.sh/uv/install.sh | sh
   export PATH="$HOME/.local/bin:$PATH"
   ```
3. In the Sprite, get the code:
   ```bash
   git clone https://github.com/nanorepublica/hackmas-elves.git ~/hackmas-elves
   cd ~/hackmas-elves
   cp .env.example .env
   nano .env
   ```
4. Set `MODEL_BASE_URL`. Look at `usage_snippet` in the output from part 3 and copy its URL up to, but not including, `/chat/completions`. If the snippet shows a different endpoint, copy the part before that endpoint's name.
5. Set `MODEL_NAME` to the model ID from part 2. Save and close.

**Test:** in the Sprite, an elf says hello.

```bash
uv run python manage.py check_model
```

If it fails:

| Message | Fix |
| - | - |
| `403` and "denies all sprites" | Check the name prefix in part 3. |
| `404` | `MODEL_BASE_URL` is wrong. Compare it with `usage_snippet`. |
| `402`, or `403` about a limit | The OpenRouter key is out of credit or at its limit. |
| Other `403` or `404` about a model | `MODEL_NAME` does not match the guardrail. |

## 5. Start the workshop

1. In the Sprite, load the made-up gifts:
   ```bash
   cd ~/hackmas-elves
   uv run python manage.py migrate
   uv run python manage.py seed_gifts
   ```
2. In the Sprite, start the web page. It restarts by itself whenever the Sprite wakes:
   ```bash
   sprite-env service register http --port 8080 --protocol http -- "$HOME/hackmas-elves/run.sh"
   ```
3. Type `exit`. Then, on your Mac, get the address:
   ```bash
   fly sprites url -o my-org elves
   ```

Leave the address private. Anyone who can open the page can approve notes and spend your model credit.

**Test:**

1. Open the address on your phone and sign in to Fly.
2. Add a gift. It appears under "On the sleigh".
3. Tap **Wake the elves** and wait. Every gift gets a draft.
4. Tap **Nice** on one note and **Naughty** on another. Each moves to its own pile.

If the page does not load, look at the log in the Sprite:

```bash
sprite-env service logs http
```

## 6. File every verdict in Box (optional)

The Box connector can read and upload across the whole account, so use a new, empty one.

1. Create a free Box account.
2. In the Fly dashboard, open **Connectors**, click **Add connection** and pick **Box**. Approve access with the new account.
3. Turn off **Allow all sprites**, set **Name Prefix** to `elves` and save.
4. Find the connector's address:
   ```bash
   fly sprites connectors find box -o my-org -s elves --json
   ```
5. In the Sprite, open `~/hackmas-elves/.env`. Set `BOX_BASE_URL` to `gateway_base_url`, exactly as shown. It ends with the connector's ID.
6. In the Sprite, run `sprite-env service restart http`.

**Test:** tap **Naughty** on a letter. A "Naughty list" folder with one file appears in Box.

## 7. Post letters by real email (optional)

1. In AgentMail, create an inbox for the elves.
2. Create an API key, limited to that inbox if you can.
3. In the Fly dashboard, open **Connectors**, click **Add connection** and pick **AgentMail**. Paste the key.
4. Turn off **Allow all sprites**, set **Name Prefix** to `elves` and save.
5. Find the connector's address:
   ```bash
   fly sprites connectors find agentmail -o my-org -s elves --json
   ```
6. In the Sprite, open `~/hackmas-elves/.env`. Set `MAIL_BASE_URL` to `gateway_base_url`, exactly as shown. It ends with the connector's ID. Set `MAIL_INBOX` to the inbox's address.
7. In the Sprite, run `sprite-env service restart http`.

**Test:** tap **Nice** on a letter, write your own address on the envelope and post it. The email arrives.

## 8. Check there is no key on the Sprite

**Test:** in the Sprite, this lists your settings, then prints `No OpenRouter key here`. The settings should only be addresses and a model name.

```bash
cat ~/hackmas-elves/.env
{ env; cat ~/hackmas-elves/.env; } | grep 'sk-or-' || echo "No OpenRouter key here"
```

## Update the workshop

In the Sprite:

```bash
cd ~/hackmas-elves
git pull
sprite-env service restart http
```
