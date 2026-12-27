<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/logo-dark.svg">
  <img src="media/logo-light.svg" width="190" alt="SecondKnock">
</picture>

# Use SecondKnock for your company

What you change, from the easiest to the most work. Commercial use needs the author's permission: see [LICENSE.md](../LICENSE.md).

## First, on your own computer

`docker compose -f compose.demo.yaml up --build --detach --wait`, then http://localhost:8080. It is the same stack as on a server, with a stand-in for the courier and three invented brands, so you can try each change below before a customer sees it. The logins are in the [README](../README.md#try-it-in-three-minutes).

## Your own server

A server is for the demo **or** for one shop, because everything on it uses one courier key.

1. Set up the server as in [deploy.md](deploy.md), but write `DEMO=false` in the settings file before the first release.
2. Release. Then, on the server, make the shop and its first user. The second command asks for a password.

   ```bash
   run="sudo /opt/secondknock/current/deploy/stack.sh exec api python -m secondknock.admin"
   $run create-shop --tenant acme --brand "Acme Shoes"
   $run create-user --tenant acme --login priya --role admin
   ```

   The brand's name must be written as the courier writes it. Repeat `create-shop` for each brand of the shop.

## Without code

| What | Where |
|---|---|
| Tone, allowed actions, languages, number of changes for each brand | The **Settings** page, as admin |
| Hours in which we may write first | `contact_from` and `contact_until` in the table `brands`. There is no screen for it yet |
| Time until the reminder and until a person takes over | `REMINDER_AFTER_MINUTES`, `HANDOVER_AFTER_MINUTES` |
| Whether an LLM helps, and which | `LLM_PROVIDER`: `none`, `sarvam`, `groq`, or `clef`, a decision model that gives a probability for each label |
| Users | `create-user`, as above. A `viewer` reads, an `agent` also takes cases over, an `admin` also changes settings |
| Colours, fonts, spacing | `frontend/src/styles/tokens.css`. [frontend/DESIGN.md](../frontend/DESIGN.md) explains it |

[.env.example](../.env.example) lists every setting of the app. `deploy/server-setup.sh` adds the server's own, such as its address and the passwords of the database.

## Your own sentences

Every chat message is in `backend/src/secondknock/replies/templates/` and every sentence of a call in `replies/calls/`, one file for each language. One notice of Telegram is in `channels/telegram.py`.

A template file has the neutral sentences first. The table `[warm]` holds the friendlier wording of the same sentences, for brands with that tone. A sentence without a warm wording is said in the neutral one, so a brand's voice can grow one line at a time.

Change a sentence and run the tests: they refuse a missing parameter and wording that promises money. Let a native speaker read each file before customers do. After a change in `replies/calls/`, make the recordings again (see [deploy.md](deploy.md)).

## Another courier

Write one class with the five methods in `backend/src/secondknock/tms/port.py`. Three promises matter:

1. Writing again with the same key does nothing again.
2. "It may have happened" is a different error from "it did not happen".
3. Reading a shipment shows what is true now.

Then change the function `connect_tms` in `backend/src/secondknock/conversation/couriers.py`, so that it returns your class. `backend/tests/integration/test_another_courier.py` is a complete example: a courier without any HTTP API, with nothing else changed. The page "Try as customer" makes practice parcels, so it also needs the class `PracticeCourier` in `tms/port.py`.

If your courier has no idempotency key, promise 1 is on you: look the shipment up before you write again.

## Another channel, such as WhatsApp

The engine takes text and gives text: `engine.receive(conversation_id, text, channel=..., client_message_id=...)`. A channel needs three things:

- a route that receives messages and checks the sender's signature,
- the provider's message ID as `client_message_id`, so that a repeated delivery changes nothing,
- a way to send the replies.

There are two examples: `backend/src/secondknock/api/chat.py` for the web chat, and `backend/src/secondknock/channels/telegram.py`, which shows a messenger from end to end: messages in, messages out, trouble in between, and silence after STOP. `channels/whatsapp.py` shows one that calls us instead, with a signature. On WhatsApp the first message must be a template approved by Meta, and after 24 hours of silence so must every other.

## Another model

A model is one value of the class `Service` in `backend/src/secondknock/understanding/llm_service.py`: an address, a price, how to ask and how to read the answer. `llm_chat.py` has two chat models and `llm_clef.py` a decision model. Budget, time limit, retry, masking and the record of each call are shared, and so is the rule that no model can make a yes on its own.

Then measure it against the rules alone: `python -m evals.compare` with a sample. A model that does not make more conversations right only adds cost and delay.

## Another language

1. Add it to `Language` in `contracts.py`, and write a database migration: two tables accept only the languages they know.
2. Add its file in `replies/templates/` and in `replies/calls/`. A test lists what is missing.
3. Add its words to `understanding/`: STOP and yes first, then days and slots.
4. Add its code for the speech service in `voice/recogniser.py`, and its name on the website in `frontend/src/lib/labels.ts`.
5. Write test conversations with a native speaker **before** you tune the rules, and keep a part that you never look at.

## Before real customers

- Turn `EVAL_ENABLED` and `SIMULATE_CUSTOMERS` off, and do not use the demo logins.
- Copy backups to another place, and restore one to prove it.
- Agree with the client: who may be contacted and when, how long data is kept (`KEEP_CUSTOMER_DATA_DAYS`), and what STOP covers.
- Start with one brand and leave a random tenth of the cases with today's process. Without that group you cannot say what you caused.
