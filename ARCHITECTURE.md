<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/logo-dark.svg">
  <img src="docs/media/logo-light.svg" width="190" alt="SecondKnock">
</picture>

# Architecture

SecondKnock talks to customers whose cash-on-delivery parcel could not be delivered, agrees a fix, and records it with the courier.

The whole design serves one sentence: **one customer decision, at most one courier action, with proof.**

## The path of one message

```mermaid
flowchart TD
    TMS[(Courier TMS)] -- "polling: the truth<br/>webhook: only a hint" --> Ingest
    CSV[CSV of shipment numbers] --> Ingest
    Ingest --> Engine[Conversation engine]
    Customer((Customer)) <--> Channel[Channel: web chat,<br/>and Telegram if set up]
    Channel <--> Engine
    Evaluator((Evaluator)) <--> Eval["/api/eval"] <--> Engine

    Engine --> Stop{STOP?}
    Stop -- yes --> Block[Block messages at once]
    Stop -- no --> Rules[Our own rules read it<br/>addresses never go further]
    Rules -- "only what is left,<br/>masked and checked" --> LLM[LLM labels it]
    Rules --> Decide
    LLM --> Decide[Decision: plain code,<br/>no network, no clock]
    Decide -- "one transaction:<br/>state + timeline + outbox" --> DB[(Postgres)]
    DB --> Writer[Writer: frozen key and body] --> TMS
    Writer -- "read back if in doubt" --> TMS
    Writer --> Reply[Approved sentence + receipt] --> Channel

    DB -- live updates --> Desk[Operations desk]
    Desk -- take over / act for the customer / give back --> Engine
    Worker[Worker] -- "reminders, handovers,<br/>unfinished writes" --> Engine
```

Rules and the LLM **understand**. Code **decides**. Approved templates **speak**. Each of the three can be tested alone, and no text that an LLM wrote ever reaches a customer.

## The voice call

A customer who does not answer the reminder gets one automated call. In this version it rings in the customer's web page, because there is no phone line behind it.

```mermaid
flowchart LR
    Mic((Customer speaks)) --> Clean["On the device: echo and noise removal,<br/>high-pass filter, 16 kHz, end of the turn"]
    Clean -- "sound of one turn" --> API --> STT[Speech to text] -- text --> Engine[The same engine]
    Engine --> Line[Approved sentence] -- "recorded once,<br/>or the browser's voice" --> Ear((Customer hears))
```

**A call is another way to type.** The text goes through the same rules as a written message, so the yes, STOP and the courier writes have one implementation and one set of tests. The voice code only knows that a call exists, who is in it, and why it ended.

- A turn has an ID. If an answer gets lost and the page sends the turn again, nothing is booked or paid for twice.
- Too quiet, distorted or cut-off sound is not sent. The voice asks again, and after three times a person takes over.
- An address is never asked for in a call. It moves to the chat, where our own rules read it.
- All calls together stop at ₹10 in 24 hours. From then on, cases go to a person without a call.

## Telegram, the second channel

If the server has a Telegram bot, a customer can take the conversation from the web page to Telegram, on their own phone. The page asks for a link that opens our bot. It holds a code for one use, and never the ID of the conversation, because that ID is the key to the web chat.

- **What they write there** goes into `Engine.receive`, exactly like a message of the web page. Telegram's own number for the message is its ID, so a message that Telegram delivers twice changes nothing.
- **What we have to say** is read from the saved messages, in their order. So reminders, news from the courier and the words of a person arrive too, and the engine does not know that Telegram exists.
- **The worker asks Telegram** for new messages. There is no public address for forged ones.
- **Telegram has no key that makes a repeated message harmless.** If it cannot be reached, we try again later. If it had the whole message and only its answer is missing, the message counts as sent.
- **After STOP** the chat's number is deleted. What was still waiting does not go out, and we could not write there even by mistake.

**WhatsApp** is a third small module of this kind, through Twilio's sandbox, and off without a Twilio account. The engine did not change for it. Twilio calls us with each message, so there the signature is the door. Our answers go out from the worker, one message every four seconds, and only within 24 hours after the customer's last one. For real customers it needs the client's business account and approved templates.

## What runs

One Linux server with Docker Compose: `proxy` (Caddy, HTTPS and the website), `api`, `worker` and `db` (Postgres 18). Only the proxy has public ports. [docs/deploy.md](docs/deploy.md) has the details.

There is no message broker and no Redis. Postgres holds the queue, the locks and the courier's rate limit. At 30 courier calls a minute it is far from its limits, and one system fewer can fail.

## Modules

| Module (`backend/src/secondknock/`) | Its one job |
|---|---|
| `tms` | Talks to the courier: retries, limits, pages, and honest errors ("it may have happened" is not "it failed") |
| `ingest` | Finds failed deliveries by polling, webhook hint or CSV, and starts one conversation for each |
| `understanding` | One message in, its meaning out: STOP, address, rules, and an LLM for the rest |
| `decisions` | Pure functions: state + meaning + brand policy give the next state, the replies and the courier actions |
| `replies` | Approved sentences in English, Hindi, Hinglish and Tamil |
| `conversation` | The engine. The only code that changes a conversation |
| `outbox` | Sends each confirmed action, proves it, and recovers after a crash |
| `channels` | Web chat, "try as a customer", and Telegram |
| `voice` | The call from the first ring to the goodbye. Sound in, text to the engine, approved sentences out |
| `safety` | Masking, the outbound guard, the promise checker, logs that cannot hold personal data |
| `metrics` | Rescues, time to resolve, cost per rescue, CSV export |
| `workers` | Everything that happens without a request |
| `api` | HTTP: evaluation, chat, desk, login, webhook |

A test (`tests/unit/test_module_borders.py`) fails if a module imports what it must not know. The website is a separate React app in `frontend/`. Its types are checked against the API's own description.

To connect another courier, write one class with five methods: see [docs/adopt.md](docs/adopt.md).

## Never twice, never lost

A courier may do the work and then lose its answer. A simple retry would book a second visit: on 24 December we sent the same booking twice to the sandbox without a key, and its timeline showed two. So:

1. **A yes becomes a row before it becomes a request.** One transaction saves the new state, the timeline entry and an outbox row with a random key and the exact request body. Both are frozen.
2. **Every retry sends the same key and the same body.** A new decision always gets a new key. We found on the sandbox that a reused key returns the *old* answer with status 200, even for a different body or shipment.
3. **One write at a time for each shipment.** The database enforces it, not a convention.
4. **An answer is believed only if it shows the values we asked for.** Otherwise we read the shipment. It must show the values *and* a timeline entry that is newer than our first attempt.
5. **If we do not know, we say so.** The customer reads "we have your request and will confirm", never "booked". The worker goes on with the same key.
6. **If it stays unclear, a person gets the case** with everything the courier shows.

The process may die between any two steps. `test_engine_crashes.py` and `test_outbox_crashes.py` kill it there and check that the work ends correctly.

**When the courier is down.** On 26 December the sandbox answered every write with an error for more than eleven hours, while its reads worked. A yes given in such a time is saved, and the customer reads that we have the request. The worker tries again with growing pauses, 12 rounds in about half an hour, and then a person gets the case. The public chat needs a fresh failed delivery, and making one is a write too. So it takes one that already waits at the courier, that nobody talked about and that is older than a day (`ingest/waiting.py`). Two visitors never get the same one.

**What we do not claim.** This is not "guaranteed exactly once". The last step relies on the courier honouring its idempotency key.

## Taking a yes back

A customer may write "wait, don't book it" while the booking is on its way. If the request has not left, it is dropped in the same transaction that stores the message. If it may be with the courier, it is marked, never sent again, and looked up until we know. Then the customer hears what really happened. If it is already booked, now or later, a person takes over, because we cannot undo it and nobody should be sent to a customer who said no. `decisions/withdrawal.py` explains the cases.

## Data model

```mermaid
erDiagram
    tenants ||--o{ brands : has
    tenants ||--o{ users : has
    users ||--o{ sessions : "signs in"
    brands ||--o{ shipments : owns
    shipments ||--o{ ndr_events : "failed attempts"
    ndr_events ||--o| conversations : starts
    conversations ||--o{ messages : contains
    messages ||--o| decisions : "a yes makes"
    users ||--o{ decisions : "or a person of the team"
    decisions ||--|{ outbox : "1 to 3 courier actions"
    shipments ||--o{ timeline_events : "history, append only"
    shipments ||--o{ opt_outs : "STOP"
    conversations ||--o{ timers : "reminder, call, handover"
    conversations ||--o{ llm_calls : "masked text only"
    conversations ||--o| calls : "one at most"
    conversations ||--o| telegram_links : "goes on there"
    calls ||--o{ speech_calls : "length and cost, no sound"
```

`rate_limits` counts courier calls for each key. `eval_runs` holds the numbers on the Quality page.

- **Every row has a tenant ID**, and foreign keys include it, so a row cannot point into another tenant.
- **The timeline cannot be edited.** A trigger refuses changes, and the app's database role has no right to make them.
- **We never store the phone number that the courier has**, only a keyed hash, which is all that an opt-out needs. If a customer types a number, it stays in that message, hidden on the desk, until the message is deleted.
- **Texts, names and addresses have an end date.** After 90 quiet days (a setting), or earlier, when a customer asks and an administrator runs the delete command, `conversation/forget.py` overwrites them in every table. The rows stay, so what was booked still counts and a receipt can still be shown, without the address. A case that nobody had finished is closed.
- **A receipt is not a table.** It is the customer's words, or the person of the team who decided it and why, the decision, the key, the attempts and the courier's confirmation, read from the rows above.

## Main decisions and what they cost

| Decision | Instead of | Why | The price |
|---|---|---|---|
| Rules + LLM understand, code decides | An LLM agent that calls the courier's API | A booking must be the same every time and explainable afterwards. An invented discount had already cost this client money | Replies are less free, and unusual wording needs the LLM or one more question |
| The customer confirms once, with weekday and date | Booking directly | A misread "kal" becomes a question, not a wrong van | One more message |
| The LLM can never make a yes on its own. If our rules see a yes beside words they do not know, we book only if the LLM also calls it a yes | Letting it confirm | A wrong yes sends a van. A missed yes costs one message | Without an LLM such a yes is asked again |
| Polling is the truth, a webhook is a hint | Trusting webhooks | The client said that they get lost, and nothing signs them | Up to 2 minutes delay for new events on the last page, 10 for the rest |
| Postgres for queue, locks and limits | Redis or Kafka | One transaction can cover state and outbox | It would need splitting far above this load |
| One server | A cluster | A pilot with 30 courier calls a minute | A few seconds away during a release. Backups are on the same machine |
| Server-side sessions | JWT | A disabled user is out at once | One database read for each request |
| Web chat, and Telegram if the server has a bot | Real WhatsApp | Business approval takes longer than the pilot's build. Telegram needs none, and it proves that a second channel leaves the engine alone | A Telegram bot may not write first, so the way in is our own page |

## Limits you should know

- **Throughput.** With 30 calls a minute and about four calls a case, one courier key handles at most seven cases a minute. That is a calculation, not a measurement. More needs a higher limit from the courier.
- **"Rescue booked" is not "delivered".** The sandbox never reports a delivery.
- **One API process.** Login and flood limits are counted in its memory.
- **Tenant separation is in the queries and foreign keys.** Row-level security in Postgres would be a second wall. It is not built.
- **The speech service hears the customer.** Text can be masked, sound cannot. That is why calls are off without a key, never ask for an address, and tell the visitor first that the speech service may keep the sound. A real client needs a written agreement before calls are switched on.
- How often the agent is right, and on which data, is in [backend/evals/README.md](backend/evals/README.md).
