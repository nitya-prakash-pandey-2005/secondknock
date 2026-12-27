<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/logo-dark.svg">
  <img src="docs/media/logo-light.svg" width="190" alt="SecondKnock">
</picture>

# Security

## Report a problem

Please use GitHub's private "Report a vulnerability" button in the Security tab, and not a public issue. This is a one-person project, so allow a few days for an answer.

## What we protect

Names, phone numbers and addresses of customers; the courier key; and the customer's right to be left alone. The threats that matter most: personal data reaching an AI provider or a log, a wrong or double booking, a message after STOP, and one tenant seeing another.

## How, and where it is tested

Test files are in `backend/tests/` unless a path is given.

| Threat | What stops it | Test |
|---|---|---|
| Personal data reaches an AI provider | Messages that may hold an address never leave our server. The rest is masked. A second check, which shares no pattern with the first, blocks what still looks personal | `security/test_masking.py`, `security/test_guard.py`, `integration/test_engine_privacy.py`, `python -m evals.run --drill` |
| Personal data in logs | A log line can only hold names of events, IDs, small numbers and values from a fixed list. The proxy and Postgres are set to log no addresses, rows or statements | `security/test_logging.py`, `deploy/stack-test.sh` |
| A submitted courier key leaks | Encrypted in the database, forgotten after 24 hours, never logged or returned, also not in error answers | `integration/test_client_leaks.py`, `security/test_api_errors.py` |
| Prompt injection | The LLM has no tools, no keys and a closed form as its answer. It cannot stop the messages or write to a customer, and it can never make a yes on its own. If our rules see a yes beside words they do not know, we book only if the LLM also calls it a yes | `understanding/test_pipeline.py`, `understanding/test_llm_answer.py` |
| A promise of money | Every sentence of the bot is an approved template, and each is checked for promises. What a person types is checked for the same words. Words that we do not know can still pass | `unit/replies/`, `integration/test_desk.py` |
| A double or lost booking | Outbox, frozen key and body. A change counts only when the courier's answer shows the values we asked for. If the answer is lost or different, we read the courier's record | `integration/test_outbox*.py`, `integration/test_engine_crashes.py` |
| A person of the team books what nobody asked for | Only the one who has taken over can act, and only with a reason from a fixed list. The receipt and the timeline name the person, and never call it a yes of the customer. The courier rules are the same as for the bot | `integration/test_desk_actions.py`, `unit/decisions/test_staff.py` |
| A customer's phone number is seen or kept | It is read from the courier after a press, only for the person who has taken over. We never store or log it, only a keyed hash, and the timeline names who looked. If a customer types a number, it stays in that message, hidden on the desk, until the message is deleted | `integration/test_show_number.py` |
| Messages after STOP | Decided by our own rules before anything else. It blocks the bot, the reminders and the staff in the same transaction | `integration/test_engine.py`, `integration/test_timers.py` |
| Reading another tenant's data | Every query names the tenant, and foreign keys include it. The answer for "not yours" and "does not exist" is the same | `integration/test_schema_rules.py`, `integration/test_desk.py` |
| Doing more than the role allows | Every route names its lowest role. A route without one must be on a short public list | `security/test_route_roles.py` |
| Password guessing | Argon2id, limits by address and by login, the same answer for unknown users | `integration/test_login.py`, `deploy/stack-test.sh` |
| Session theft, requests from other sites | `__Host-` cookie, `HttpOnly`, a CSRF token, two hours idle, twelve hours at most. Only a hash of the cookie is stored | `integration/test_sessions.py` |
| A customer's voice is kept or leaked | The sound lives in memory while it is recognised. We never store or log it, and we send nothing but the samples. A call never asks for an address. Without a speech key there are no calls | `integration/test_calls.py`, `unit/voice/` |
| Scripts in the browser | React text only, and a content policy without inline scripts or styles. WebAssembly is allowed from our own site only, for the noise remover of a call | `frontend/e2e/`, `deploy/stack-test.sh` |
| Formulas in the CSV export | No cell can start like a formula | `integration/test_export.py` |
| Forged webhooks | A webhook can only make us read a shipment again. Nothing in it is believed | `integration/test_ingest.py` |
| Somebody else gets into a chat through Telegram | The link holds a random code, good for one use and 15 minutes, and stored as a hash. It is not the ID of the conversation | `integration/test_telegram.py` |
| Telegram chats are used for something else | The chat's number is encrypted. It is deleted after a STOP, and otherwise with the texts. After a STOP only a keyed hash of it stays, so that we never write there again. No name or username is read. The bot's key is in no error and no log | `integration/test_telegram.py`, `unit/test_telegram_bot.py` |
| Forged WhatsApp messages | Every request must carry Twilio's signature over our own address and all fields. It is compared in constant time, and no field is looked at before it is right. The same message twice acts once. Without the settings for WhatsApp the address does not exist | `unit/test_twilio.py`, `integration/test_whatsapp.py` |
| WhatsApp shows us the customer's phone number | It is stored only encrypted, with a key made for this one use, and as a keyed hash. The encrypted one is deleted after a STOP, and otherwise with the texts. The number and the profile name are on no page, in no log and in no error | `integration/test_whatsapp.py` |
| Customer data is kept for ever | Texts, names and addresses are overwritten after 90 quiet days (`KEEP_CUSTOMER_DATA_DAYS`), or earlier, when a customer asks and an administrator runs the delete command (see [docs/deploy.md](docs/deploy.md)). Kept on purpose: the keyed hash of the phone number, so that a STOP holds for the next parcel too (in the demo a STOP covers one parcel); after a STOP in Telegram the keyed hash of that chat; what was agreed and what the courier confirmed, without the address; and the timeline, which holds no personal text | `integration/test_forget.py` |
| Rewriting history | The app's database role cannot change or delete the timeline, and a trigger refuses it too | `integration/test_database_roles.py`, `deploy/stack-test.sh` |
| Private data in this repository | A test fails on data files, key files and phone numbers outside a reserved test range | `repo/test_no_private_data.py` |

Containers run without root, with a read-only file system and without extra rights. Only the proxy has public ports, and the database has no way to the internet.

## What is open to everyone on purpose

- **`/api/eval`** has no login, because the brief fixes its shape. It is off unless `EVAL_ENABLED=true`. A valid courier key opens a conversation, and only who knows its 256-bit ID can write in it. Turn it off for a real client.
- **"Try as customer"** and the **guest view of the desk**. A guest reads only the demo, and sees no street address, pincode or full name. The city is shown.
- **The demo logins in the README.** They reach only the demo tenant, whose shipments are the sandbox's invented ones.

## Not done yet

We would rather say it here than have you find it.

- No two-factor login. Needed before the first real client.
- Backups are on the same server as the database.
- No row-level security in Postgres as a second wall between tenants.
- No outside penetration test.
- **Voice calls send sound to Sarvam AI.** Sound cannot be masked as text can. We keep no sound, but Sarvam may: its documentation describes a "No retention (0 days)" setting for its APIs, and on 25 December 2026 our account did not offer it. So the page tells the visitor before the call, a call never asks for an address, and a real client needs a written agreement with the service before calls are switched on (see [docs/deploy.md](docs/deploy.md)).
- **Telegram carries what is written there**, also an address. It is off without a bot's key, nobody is taken there without pressing the button, and the page says it.
- **Twilio and WhatsApp carry what is written there**, also an address and the phone number. It is off without a Twilio account, nobody is taken there without pressing the button, and the page says it. Twilio may keep the messages in its own log.
- A real client needs a data processing agreement. This project has no template for one.
