<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/logo-dark.svg">
  <img src="media/logo-light.svg" width="190" alt="SecondKnock">
</picture>

# Deploy SecondKnock

One Ubuntu 24.04 server runs everything in Docker. You work from Git Bash on your own computer.

## What runs

| Container | What it does |
|---|---|
| `proxy` | Caddy. The only one the internet can reach. Gets the HTTPS certificate, serves the website, passes `/api` on. |
| `api` | Our Python server. |
| `worker` | Everything that happens without a request: finds new failed deliveries, sends the one reminder, starts the one call, hands cases to a person, carries Telegram messages, sends the ones for WhatsApp, plays the simulated customers, deletes old customer data, and finishes courier writes that were interrupted. |
| `migrate` | Brings the database tables up to date, sets permissions, then stops. |
| `db` | Postgres. The data is in a Docker volume, so it survives restarts and releases. |

**Two database roles.** `migrate` uses the owner role, which may change tables. `api` and `worker` use the app role, which cannot change tables and cannot edit or delete the timeline. A break-in through the API therefore cannot rewrite the history.

**Secrets** live in one file on the server, `/etc/secondknock/settings`, which only root can read: the app reads environment variables only, and a Compose secret file would have to be readable by more than root. Docker keeps a container's variables where only root can see them, so do not add your user to the `docker` group.

**Logs** hold no customer data: the API logs event names and numbers, the proxy leaves out web addresses, and Postgres is set to never write row values or statement text to its log.

## First setup

You need the server's name pointing to its IP address (Azure can give it one: *DNS name label*), ports 80 and 443 open to everyone, and port 22 open to you only.

```bash
export HOST=<server name>
export SSH_KEY=~/.ssh/<your key file>
```

1. Prepare the server. This installs updates, Docker, a swap file and automatic security updates, turns password login off, and makes the settings file with random secrets. It is safe to run again.

   ```bash
   ssh -i "$SSH_KEY" azureuser@"$HOST" 'sudo bash -s' < deploy/server-setup.sh
   ```

   If it ends with "needs a restart", run `ssh -i "$SSH_KEY" azureuser@"$HOST" sudo reboot` and wait a minute.

2. Fill in the settings: `SITE_ADDRESS` (the server name, without `https://`) and `TMS_API_KEY`. Copy `SECRET_KEY` to your password manager: a backup is of little use without it.

   ```bash
   ssh -t -i "$SSH_KEY" azureuser@"$HOST" sudo nano /etc/secondknock/settings
   ```

3. Make the first release (next section).

## Release

Commit first: only committed code is sent.

```bash
bash deploy/release.sh "$HOST"
```

What happens on the server, in order:

1. The code arrives over SSH in its own folder, named after the commit. The server needs no GitHub login.
2. The images are built. The old release is still running.
3. The database is backed up, then migrated. If the migration fails, the script stops and the old release keeps running.
4. The demo gets its three brands and its guest, if they are missing. `DEMO=false` in the settings file skips this.
5. The new containers replace the old ones. The site is away for some seconds.
6. The script waits until all of them are healthy, and asks `/readyz` through the proxy. If there is no good answer in time, the previous release is started again.

If your connection breaks halfway, run the same command again.

After the first release, make the people who may use the desk. The command asks for a password:

```bash
ssh -t -i "$SSH_KEY" azureuser@"$HOST" sudo /opt/secondknock/current/deploy/stack.sh exec api \
  python -m secondknock.admin create-user --tenant demo --login agent --role agent
```

The Quality page shows the newest saved evaluation. To save the report of this release, on the server:

```bash
cd /opt/secondknock/current
sudo deploy/stack.sh run --rm --no-deps -v "$PWD/backend/evals:/app/evals:ro" api \
  python -m evals.save evals/reports/rules.json
```

To check a release from end to end, play five customers against the real courier sandbox and read its list as polling does. It needs `EVAL_ENABLED=true` and `TMS_API_KEY`:

```bash
ssh -i "$SSH_KEY" azureuser@"$HOST" sudo /opt/secondknock/current/deploy/stack.sh \
  exec -T api python - < deploy/live-check.py
```

After changing the settings file, run the release command again to apply it. The two database passwords are the exception: they are set when the database is first made.

## The courier's webhook

You do not need it. Polling finds every new failed delivery, within 2 minutes on the last page of the courier's list and within 10 on the others. The webhook only makes us look earlier, and the client says that it loses events. Nothing here registers it for you. To have it, tell the courier our address once, with your own key:

```bash
curl -X POST "https://d2fx6o52qv8n2b.cloudfront.net/v1/webhooks" \
  -H "Authorization: Bearer $TMS_API_KEY" -H "Content-Type: application/json" \
  -d "{\"url\": \"https://$HOST/api/webhooks/tms\"}"
```

We believe nothing in such a message but the shipment number, and then ask the courier about that shipment.

## Voice calls

A customer who does not answer the reminder gets one automated call, which rings in their browser page. Speech is turned into text by [Sarvam AI](https://docs.sarvam.ai). **Without `SARVAM_API_KEY` there are no calls**, and the website does not mention them. With the key, calls are on.

1. In Sarvam's dashboard, do two things **before** the key is used. We keep the words like any other message, and never the sound, but Sarvam has its own rules.
   - *Settings → Organisation → General*: switch off the training of models on your data.
   - *Settings → Workspace → Data policy*: if there is a retention period for the model APIs, set it to "No retention (0 days)". [Sarvam's documentation](https://docs.sarvam.ai/api/platform/data-retention) describes it, but on 25 December 2026 our account showed only "Content Agents" and "Voice Agents", which this project does not use. Without that setting, assume that Sarvam keeps what it is sent. The call page says so to the visitor. If you do get the setting, or an agreement with Sarvam, change that sentence in `frontend/src/voice/CallPanel.tsx`.
2. Make the audio files of our approved sentences, once, on your own computer. This costs money, so without `--yes` the command only tells how much. Until the files exist, the browser's own voice speaks.

   ```bash
   export MSYS_NO_PATHCONV=1
   read -rs SARVAM_API_KEY && export SARVAM_API_KEY
   docker compose -f compose.dev.yaml run --rm --no-deps -e SARVAM_API_KEY dev \
     uv run python -m secondknock.voice.make_clips --yes
   ```

   Sarvam sends 128 kbit/s, far more than speech needs. Make them smaller, or a call starts to speak late on a slow phone:

   ```bash
   cd frontend/src/voice/clips
   for f in *.mp3; do ffmpeg -v error -i "$f" -ac 1 -b:a 48k -y /tmp/clip.mp3 && mv /tmp/clip.mp3 "$f"; done
   ```

   Listen to some of them, then commit `frontend/src/voice/clips`. After a sentence has changed, a test fails until you run this again; it only makes what is new.
3. Put the key in the settings file on the server and release.

Speech costs ₹0.49 for each minute that the customer speaks, without tax. All calls together stop at ₹10 in 24 hours (`voice/ledger.py`), and from then on cases go to a person without a call.

## Telegram

A customer can take a conversation from the website to Telegram, on their own phone. **Without `TELEGRAM_BOT_TOKEN` nobody is offered it.** No public address is needed: the worker asks Telegram for new messages.

1. In Telegram, open [@BotFather](https://t.me/BotFather), send `/newbot`, and choose a name and a username that ends in `bot`. It answers with a token. Whoever has the token controls the bot, so treat it like a password.
2. Put it in the settings file on the server as `TELEGRAM_BOT_TOKEN=...`, and release.
3. Open "Try as customer", start a conversation, and press "Continue in Telegram".

One bot belongs to one server: two that ask with the same token take messages away from each other. From the moment of connecting, Telegram carries every new message of the conversation, also one with an address that the customer writes there or on the website. Tell your customers, as the page does.

## WhatsApp, through Twilio's sandbox

A customer can also take a conversation to WhatsApp. This uses Twilio's sandbox: a test number that many Twilio customers share. It is for trying out, not for real customers. **Without all four settings nobody is offered it, and the server does not even have the addresses for it.**

**A new free account is not enough.** It has no sandbox, but a page called "Try out WhatsApp". By [Twilio's own description](https://www.twilio.com/docs/usage/trials/try-out-whatsapp), read on 28 December 2026, that sends only Twilio's templates, and our bot writes its own replies. The steps below need an account whose Console still shows the sandbox. We have tested the channel against a stand-in for Twilio, not against the real one.

1. Make an account at [twilio.com](https://www.twilio.com/try-twilio) and confirm your own phone number.
2. In the Twilio Console, open Messaging > Try it out > Send a WhatsApp message, and accept the terms. The page shows the number of the sandbox and a sentence like `join two-words`.
3. On the first page of the Console, copy the Account SID and the Auth Token. Whoever has the token can use the account, so treat it like a password.
4. Put them in the settings file on the server, and release:

   ```
   TWILIO_ACCOUNT_SID=AC...
   TWILIO_AUTH_TOKEN=...
   TWILIO_WHATSAPP_NUMBER=...
   TWILIO_JOIN_WORDS=...
   ```

   The number is the one of the sandbox, digits only with the country code. The join words are the two words after `join`. `SITE_ADDRESS` is there already, and must be the name that people open.
5. In the Console, open Sandbox settings > Sandbox configuration. In "When a message comes in" write `https://<your SITE_ADDRESS>/api/webhooks/whatsapp`, choose the method POST, and save. The address must be exactly this one, because Twilio signs it and we check the signature.
6. A trial account sends only to phones that it knows, five at most. Add each phone of your testers in the Console under Phone Numbers > Manage > Verified Caller IDs.
7. Open "Try as customer", start a conversation, press "Continue in WhatsApp", and send the two messages that the page shows, one after the other.

If the button does not appear, one of the four settings is missing or cannot be right: an Account SID is `AC` and 32 more characters. If you write in WhatsApp and nothing comes back, look in the Console under Monitor > Logs > Errors. An entry with 403 means that the address of step 5 or the Auth Token is not the one the server has. Error 63015 means that this phone has not joined, or is not on the list of step 6.

What the sandbox does not allow:

- A phone has to join again after three days. The conversation stays connected.
- One message in three seconds for everybody together, and 100 WhatsApp messages in a trial account. So we join texts that wait into one message, and do not repeat a message that Twilio refuses. The web page always has all of them.
- Without a template approved by Meta, a message may only go out within 24 hours after the customer's last one. So our reminder stays on the web page, and whatever comes later waits until the customer writes again.
- STOP also leaves the sandbox. If Twilio passes it on to us, we record it like every other STOP.

From the moment of connecting, Twilio and WhatsApp carry every new message of the conversation, also one with an address. Tell your customers, as the page does. To switch it off, empty `TWILIO_AUTH_TOKEN` and release.

## Delete customer data

Once an hour the worker looks for conversations without anything new for `KEEP_CUSTOMER_DATA_DAYS` (90 by default). It overwrites their texts, deletes the name and the address, and closes the case. What was agreed and what the courier confirmed stays, so old bookings still count on the desk. [SECURITY.md](../SECURITY.md) lists what is kept and why.

If a customer asks earlier, delete one parcel at once:

```bash
sudo /opt/secondknock/current/deploy/stack.sh exec api \
  python -m secondknock.admin forget --tenant acme --awb AWB123
```

It cannot be undone. A nightly backup still holds the data until it is deleted too, after 7 days. After a restore, the database `secondknock_replaced` holds it as well: drop it when you no longer need it. The next run of the worker deletes again what is too old, but repeat a deletion that a customer had asked for.

## Go back

```bash
bash deploy/release.sh "$HOST" rollback
```

This starts the previous release on the **same** database. The tables are not changed back, so a migration must only add things that the older code can ignore. Remove a column one release after the code stops using it. The next release must still contain that migration file, or its migration step stops.

## Back up and restore

A copy is made every night at 03:00 Indian time and before every release, and kept for 7 days in `/var/backups/secondknock`. The copies are on the same server: if the server is lost, they are lost. They hold customer data, so treat a copy like the database itself.

On the server:

```bash
sudo ls -l /var/backups/secondknock
sudo /opt/secondknock/current/deploy/backup.sh          # make one now
sudo /opt/secondknock/current/deploy/restore.sh /var/backups/secondknock/<file>.dump
```

A restore loads the copy into a new database first, and only then swaps the two. A damaged file cannot harm the live data. The replaced database is kept as `secondknock_replaced` until the next restore.

On a new server: do the first setup, put the **old** `SECRET_KEY` in the settings file, release, then restore.

## Look at it

On the server:

```bash
sudo /opt/secondknock/current/deploy/stack.sh ps                       # what is running
sudo /opt/secondknock/current/deploy/stack.sh logs --tail 50 api       # or proxy, db
sudo /opt/secondknock/current/deploy/stack.sh logs --follow
systemctl list-timers secondknock-backup.timer                         # next backup
sudo journalctl -u secondknock-backup                                  # past backups
```

`/healthz` says the API process is alive. `/readyz` says it can also reach a migrated database.

| You see | Meaning |
|---|---|
| Browser: certificate error | The name does not point to this server yet, or port 80 is closed. Look at the `proxy` log. |
| 502 | The proxy runs, the API does not. Look at the `api` log. |
| `/readyz` says `unavailable` | The database is away or not migrated. The `api` log has a `not_ready` line with the error's type. |
| `Missing or invalid settings: ...` in the `api` log | Fix that name in the settings file, then release again. |
| The disk is full | `sudo docker system df` shows what uses it. `sudo docker builder prune` removes old build files, never data. |

## Try it on your own computer

`deploy/stack-test.sh` does a full release with throwaway values, checks it and removes it. It needs Linux with Docker. `deploy/demo-test.sh` does the same with the demo for your own computer (`compose.demo.yaml`), which runs on Windows and macOS too. CI runs both for every pull request and every push to `main`.
