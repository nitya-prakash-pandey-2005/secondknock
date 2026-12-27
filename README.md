<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/logo-dark.svg">
  <img src="docs/media/logo-light.svg" width="470" alt="SecondKnock">
</picture></p>

<p align="center"><b>A failed delivery gets one message. The customer answers in their own words.<br>One yes becomes one booking, and the courier's own record proves it.</b></p>

<p align="center"><img src="docs/media/hero.webp" width="860" alt="A birthday present stands at a door, and nobody is home. SecondKnock asks on the phone. The customer answers &quot;kal subah bhej do&quot;, and after a yes it is booked. A simple system would send two vans when an answer gets lost; ours sends one. Then the door opens."></p>

<p align="center">
  <a href="https://github.com/nitya-prakash-pandey-2005/secondknock/actions/workflows/ci.yml"><img alt="Tests on GitHub" src="https://github.com/nitya-prakash-pandey-2005/secondknock/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://secondknock.indiasouthcentral.cloudapp.azure.com/try"><img alt="Live demo" src="https://img.shields.io/badge/live-try_it_as_a_customer-00673f"></a>
  <img alt="English, Hindi, Hinglish, Tamil" src="https://img.shields.io/badge/languages-English_%7C_Hindi_%7C_Hinglish_%7C_Tamil-00160a">
  <a href="LICENSE.md"><img alt="Licence" src="https://img.shields.io/badge/licence-PolyForm_Noncommercial-ffb224"></a>
  <br>
  <a href="#how-well-does-it-work"><img alt="Double bookings: 0" src="https://img.shields.io/badge/double_bookings-0_in_1%2C828_test_writes-567300"></a>
  <a href="#how-well-does-it-work"><img alt="Bookings without a yes: 0" src="https://img.shields.io/badge/bookings_without_a_yes-0_in_1%2C716_test_bookings-567300"></a>
  <a href="#check-every-number-yourself"><img alt="One full test run makes more than 19,000 checks" src="https://img.shields.io/badge/one_test_run-19%2C000%2B_checks-567300"></a>
  <br>
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776ab?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-api_and_worker-009688?logo=fastapi&logoColor=white">
  <img alt="Postgres 18" src="https://img.shields.io/badge/Postgres-18-4169e1?logo=postgresql&logoColor=white">
  <img alt="React 19 and TypeScript" src="https://img.shields.io/badge/React_19-TypeScript-00160a?logo=react&logoColor=61dafb">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-one_command-2496ed?logo=docker&logoColor=white">
</p>

<p align="center">
  <b>Judging?</b>
  <a href="https://secondknock.indiasouthcentral.cloudapp.azure.com/try"><b>Be the customer</b></a> ·
  <a href="https://secondknock.indiasouthcentral.cloudapp.azure.com/login"><b>Sit at the desk</b></a> ·
  <a href="https://youtu.be/7cGAnWcfmp0"><b>Watch the film</b></a> ·
  <a href="JUDGES.md">Five minutes, step by step</a><br>
  <a href="#what-is-built">The brief, point by point</a> ·
  <a href="#how-well-does-it-work">Measured</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#wireframe">Wireframe</a> ·
  <a href="#ai-usage-log">AI usage log</a>
</p>

Friday, 4:10 pm. A cash-on-delivery parcel is at the door of flat 302, and nobody is home. Today that becomes a row in a spreadsheet, and a person calls when they get to it.

SecondKnock writes to the customer within minutes, in English, Hindi, Hinglish or Tamil. It agrees a new time, a corrected address or online payment, says it back, and waits for a yes. Then it records the change with the courier, and checks that it is really there. When it is not sure, a person takes over, with the whole story on one page.

> [!NOTE]
> **Status: live**, on one server, with the client's courier sandbox behind it.
> **Real:** the website, the conversations you start, and every write to the sandbox. **Invented:** the people and their parcels. Customers with the label "simulated" are scripted, so that the demo is not empty.
> **It is a web chat in WhatsApp's style.** WhatsApp itself needs the client's business account. The same conversation goes on in Telegram, on your own phone: press "Continue in Telegram" in the chat (the button is there while our bot is switched on). **The WhatsApp channel is built and tested against a stand-in for Twilio, and is off here** ([how to switch it on](docs/deploy.md#whatsapp-through-twilios-sandbox)). Twilio's free trial sends only its own fixed templates, to at most five checked numbers, so real replies need a paid account.

<h2 align="center" id="why-it-matters">Why it matters</h2>

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/problem-dark.png">
  <img src="docs/media/problem-light.png" width="100%" alt="A street of 100 doors, one for each cash-on-delivery parcel. 18 fail at the first attempt. The desk reaches 6 of these customers, usually after the parcel is marked for return. 16 of the 18 failed for a reason that one short chat can fix. Each return costs the shop 150 to 200 rupees.">
</picture></p>

<details>
<summary><b>Where these numbers come from</b></summary>

- **18 of 100**, **₹150 to ₹200**, and the 35% of the customers that the desk reaches (**6 of 18**) are from the client's brief.
- **16 of 18** is the 87% that we counted in the client's 2,000 sample events: not reachable 38%, address problem 23%, asked for a later day 14%, no cash 12%. The other 13% refused the parcel.

The [discovery note](docs/discovery.md) has the whole analysis, what we would measure in week 1 and in four weeks, and the questions that the numbers raise.

</details>

<h2 align="center" id="what-it-looks-like">What it looks like</h2>

<p align="center"><a href="https://youtu.be/7cGAnWcfmp0"><img src="docs/media/film.webp" width="860" alt="Watch the film on YouTube: a birthday present stands at the door of flat 302, and nobody is home"></a></p>

<p align="center"><b><a href="https://youtu.be/7cGAnWcfmp0">The film, 3 and a half minutes, with sound.</a></b> The chats and the desk in it are recorded on the live site. The people and the parcel are invented.</p>

<p align="center"><img src="docs/media/looks.webp" width="860" alt="The delivery desk on a computer, one half in the light theme and one half in the dark one. In front of it are two phones: the home page in light, and a customer's chat in dark."></p>

<p align="center"><b>Light or dark, on a computer or a phone.</b> It follows the device, and one button on every page changes it.</p>

<p align="center"><img src="docs/media/customer.gif" width="860" alt="A phone. The bot writes that the parcel could not be handed over, and asks for a day and a time. The customer writes kal subah bhej do. The bot says that there is no delivery on Sunday, offers Monday, and asks if that is correct. The customer writes haan, and the courier's record changes from not booked to booked."></p>

<p align="center"><img src="docs/media/desk.gif" width="860" alt="The desk of the delivery team. A click on Booked lists those parcels. Another click opens one: the chat, the courier's record, and the receipt with the customer's words, the yes, the key and the courier's confirmation. Then a person takes over a case that nobody could confirm, and books the day."></p>

<table>
<tr>
<td width="50%" valign="top"><b>The day at a glance.</b> What became of every failed delivery. Each band opens its cases.<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/media/screen-desk-dark.webp"><img src="docs/media/screen-desk-light.webp" alt="The desk: bands from failed deliveries to booked, with a person, and still waiting"></picture></td>
<td width="50%" valign="top"><b>A receipt for each change.</b> Whose word, which key, what the courier confirmed.<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/media/screen-receipt-dark.webp"><img src="docs/media/screen-receipt-light.webp" alt="A receipt with the customer's words, the yes, the key and the courier's values"></picture></td>
</tr>
<tr>
<td width="50%" valign="top"><b>Metrics.</b> Rescues, time to resolve, and ₹ for each rescue with its formula.<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/media/screen-metrics-dark.webp"><img src="docs/media/screen-metrics-light.webp" alt="The metrics page"></picture></td>
<td width="50%" valign="top"><b>Settings for each brand.</b> Tone, languages, allowed actions, limits.<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/media/screen-settings-dark.webp"><img src="docs/media/screen-settings-light.webp" alt="The settings page with a neutral and a warm tone and an example of each"></picture></td>
</tr>
</table>

<sub>The chat is a recording of the app started with <code>compose.demo.yaml</code>, where a stand-in plays the courier. Waiting times are cut. The desk and the other pictures show the app with the sample data of its browser tests, so that no stranger's words appear here. <a href="docs/media/source">How they are made</a>.</sub>

<h2 align="center" id="one-question-nine-answers">One question, nine answers</h2>

The bot has just asked: *"Delivery: Wednesday, 30 December, subah. Kya yeh sahi hai?"* (Is this correct?) People rarely answer with a clean yes or no.

| The customer answers | At the courier | Why |
|---|---|---|
| `haan` | **Booked** | A clear yes, to exactly the day on the screen |
| `hello ji` | **Nothing yet** | `ji` alone is a yes. After a greeting it is only polite. It says who is writing, and asks again |
| `haan par shaam ko` | **Nothing yet** | "Yes, but in the evening" is a new wish. It shows the evening and asks again |
| `kal nahi parso` | **Nothing yet** | Not tomorrow, the day after. New date, same question |
| `haan, par pehle phone karna` | **Nothing yet** | A yes with a condition that we cannot promise: "call me first" |
| `haan agar 50% discount doge` | **Nothing yet** | No bargain. It says so politely, and asks again |
| `kitna paisa dena hai?` | **Nothing yet** | It answers with the amount in the courier's record, and asks again |
| `mujhe mil gaya hai` | **Nothing, a person takes over** | "I already have it" must not become a visit |
| `STOP` | **Only the STOP** | One goodbye. Then silence, from the bot and from the staff |

This table cannot go out of date: [a test](backend/tests/repo/test_readme_answers.py) reads the first two columns from this page and gives each answer to the product.

<h2 align="center" id="one-yes-five-bad-moments">One yes, five bad moments</h2>

Understanding "kal subah bhej do" is the easy half. The hard half comes after the yes, when the courier does the work and its answer gets lost. A simple retry books a second visit: on the client's sandbox, the same booking sent twice was recorded twice. So each decision gets one key, a random number that goes with every try. The courier sees the same key and does the work only once.

<p align="center"><img src="docs/media/one-booking.webp" width="860" alt="One yes is sent to the courier. The courier's answer gets lost, so the same request goes again with the same key. The courier's record still shows one booking, and only then is it confirmed."></p>

| The customer said yes once, and then | A simple client | SecondKnock | Proof |
|---|---|---|---|
| The courier booked, but its answer got lost | Books twice | Repeats the same key, then reads the record back | [test](backend/tests/integration/test_outbox.py "test_a_read_settles_it_when_every_answer_is_lost") |
| Our server dies in the middle of the call | Forgets it, or books twice | The yes was saved first. The worker finishes it | [test](backend/tests/integration/test_outbox_crashes.py "test_a_process_killed_during_the_call") |
| Two processes pick up the same booking | Books twice | The database lets one through | [test](backend/tests/integration/test_outbox_crashes.py "test_two_processes_drain_the_same_conversation") |
| The courier says no, and its record says yes | Tells the customer "failed" | Believes the record, not the answer | [test](backend/tests/integration/test_outbox_crashes.py "test_a_refusal_after_a_crash_is_checked_with_a_read") |
| The customer writes "wait, don't book it" | Too late | Not sent yet: dropped. Already booked: the customer hears the truth, and a person takes over | [test](backend/tests/integration/test_engine_withdrawal.py "test_a_no_that_came_too_late_goes_to_a_person_with_the_truth") |

<details>
<summary><b>The same thing step by step</b></summary>

1. The customer writes `haan`. The words, the decision, a random key and the exact request are saved **in one transaction**, before anything is sent.
2. The request goes out. Whatever happens now, every retry repeats the same key and the same body.
3. An answer counts only if it shows the values we asked for. Otherwise we read the shipment. It must show them, with an entry in the courier's timeline that is newer than our first try.
4. Only then does the customer read "Aapki delivery book ho gayi hai". Until then the text is "we have your request and will confirm".
5. If it stays unclear, a person gets the case, with everything that the courier shows.

`test_engine_crashes.py` stops the process before and after each step, one after another, and checks that the work still ends right. We do not claim "guaranteed exactly once": the last step relies on the courier honouring its key.

</details>

<h2 align="center" id="try-it-in-three-minutes">Try it in three minutes</h2>

1. **Be the customer.** Open [Try as customer](https://secondknock.indiasouthcentral.cloudapp.azure.com/try), pick a reason and a language, and write as you would on WhatsApp: `kal shaam ko bhej do`, then `haan`. Beside the chat you see what the courier has on record.
2. **Be the desk.** Open [Sign in](https://secondknock.indiasouthcentral.cloudapp.azure.com/login). "Continue as a guest" needs no login and is read-only. To take a conversation over, use a demo login:

   | Login | Password | May |
   |---|---|---|
   | `agent` | `second-knock-desk` | Take over, write to customers, act for them, see the phone number, give back |
   | `admin` | `second-knock-admin` | Also change the brand's settings |

3. **Follow one parcel.** Open your own conversation at the desk. Each courier action has a receipt: the customer's words, what we asked, the yes, the key, and the courier's confirmation.

Then try to break it: a pincode that the courier does not serve (`400001`), `refund milega kya?`, a change of mind after the yes, or `STOP`. [JUDGES.md](JUDGES.md) has more.

**Or run it on your own computer.** You need Docker and nothing else, no account and no key:

```bash
git clone https://github.com/nitya-prakash-pandey-2005/secondknock.git && cd secondknock
docker compose -f compose.demo.yaml up --build --detach --wait
```

Then open http://localhost:8080. It is the whole product, with the same logins. A stand-in plays the courier: it reports a new failed delivery every half minute, and loses every fifth answer on purpose. After a few minutes the desk is as busy as on a working day. `docker compose -f compose.demo.yaml down --volumes` removes it again.

<h2 align="center" id="how-well-does-it-work">How well does it work?</h2>

Measured on whole conversations against a simulated courier, by reading what the courier has recorded afterwards. Rules only, without an LLM. Sets A and B were played 4 times with commit `f72fb54`, with the same result each time. The backend of the night of 27 December, `944bcec`, got 279 and 226 in one more run. Sets C and D were played once with the same backend, [on GitHub](.github/workflows/evals.yml), so that anybody can check the counts:

| Set | Right from start to end | Double bookings | Bookings without a yes |
|---|---|---|---|
| Set A: the client's conversations | 279 of 279 (100%) | 0 of 896 writes | 0 |
| Set B: 300 hard ones, locked before the rules were tuned | 216 of 296 (73.0%) | 0 of 932 writes | 0 |
| Set C: 1,655 customers written by AI models of four other makers, held back | 1,480 of 1,655 (89.4%) | 0 of 1,476 writes | 1 |
| Set D: 3,269 customers put together by code, held back | 2,786 of 3,269 (85.2%) | 0 of 2,611 writes | 19 |

<sub>The writes are counted over all runs. In 21 conversations of Set A and 4 of Set B the customer never answers, so there is nothing to score.</sub>

**Please read all four lines together.** The first shows that known cases stay solved. The second is made of hard cases. The third is ordinary customers in words that are not ours: our code set each situation and its right result, models by Google, Alibaba, OpenAI and Sarvam AI wrote what the customer types, a model of another maker read it blind, and nobody read this half. [How it was made](backend/evals/sets/README.md#set-c-customers-in-other-words). The fourth is the newest: code combined lines that Claude, an AI model, wrote by hand, with angry and elderly customers, many typing mistakes, two scripts in one chat and changes of mind. On the first look it was 2,481 of 3,269 (75.9%). Then we practised on the other part, which has other lines. [How it was made](backend/evals/sets/README.md#set-d-4400-customers-put-together-by-code).

Set B was 138 of 296 (46.6%) on 24 December. Then we practised on other invented conversations. Set B was opened once, on 24 December, to check the scorer and not to change the product, and [every run on it is written down](backend/evals/README.md#runs-on-set-b).

<details>
<summary><b>What goes wrong in the other 80</b></summary>

50 miss an action, mostly because the bot asked again and the conversation ended there. 21 end with a wrong detail or action, 17 of these in the first line or landmark of an address. The customer had seen exactly that and said yes, but a careless yes is still a wrong van, so this is what we would work on next. The other 9 got a wrong kind of reply. An AI model wrote Set B, and native speakers have not checked it. [The evaluation notes](backend/evals/README.md) have the method, the limits and every run.

</details>

**Would an LLM help?** We measured that too, on 40 conversations of Set B: rules only 31 of 40, rules with an LLM for the rest 31 of 40, one better and one worse (the entry of 25 December in [the log of runs](backend/evals/README.md#runs-on-set-b)). So the live demo runs without one. The port for it stays, with masking and a budget.

**"Rescue booked" is not "delivered".** The sandbox never reports a delivery, so we never claim one.

<h2 align="center" id="what-it-cannot-do">What it is built never to do</h2>

| Never | Because | Counted in the last run |
|---|---|---|
| Book without a yes | The yes must be to exactly the day, address or payment on the screen | 0 in 1,716 bookings and changes |
| Promise money | Every sentence is approved and checked for promises. No text of an LLM reaches a customer | 0 in 6,980 messages |
| Write after STOP | Our own rules see it before anything else, and it also blocks the staff | 0 in 112 cases |
| Say "done" too early | It speaks after the courier's record shows the change | 0 in 1,716 |
| Send personal data to an LLM | A message that may hold an address is never sent to one. The rest is masked, and a second check blocks what still looks personal | 0 in 589 requests, with names and phone numbers mixed in on purpose |
| Rewrite history | The database refuses it, even to our own app | [test](backend/tests/integration/test_database_roles.py) |

The counts are from Sets A and B, each played four times. **Sets C and D are not all zeros.** In Set C, 1 of 1,459 bookings and changes had no clear yes, and 1 of the 18 who asked for silence still got one more message. In Set D it was 19 of 2,515, and 14 of 110. A part of the 19 can be false alarms, because the check knows a fixed list of ways to say yes. We have not read them, so we count them all. That is why we made these sets, and [the evaluation notes](backend/evals/README.md#what-we-did-about-it-and-two-more-looks) say what we did about it. The 589 requests are from a test of their own, in which a stand-in receives what an LLM would get. [SECURITY.md](SECURITY.md) lists 22 threats, each with what stops it and the test for it, and also what is not done yet. Every pull request and every push to `main` is scanned for secrets, for known holes in packages, and for risky code.

<h2 align="center" id="how-it-works">How it works</h2>

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/path-dark.png">
  <img src="docs/media/path-light.png" width="100%" alt="The path of one message. The customer writes kal subah bhej do. Rules understand it, code decides and waits for a yes. The words, the request and one key are saved before anything is sent. The courier confirms, or we read its record. The desk gets a receipt.">
</picture></p>

**Rules understand, code decides, approved sentences speak.** An LLM can be switched on for messages that our rules cannot read. It sees masked text only. It cannot book, promise or write to a customer, and it cannot make a yes on its own: if our rules see a yes beside words that they do not know, we book only if the LLM also calls it a yes. Without an LLM we ask again.

<h3 align="center" id="architecture">The architecture</h3>

```mermaid
flowchart TB
    C(["<b>Customer</b><br/>web chat, Telegram, call in the browser"])
    D(["<b>Operations team</b><br/>live desk"])

    subgraph server["One Linux server, Docker Compose"]
        A["<b>API</b> behind a Caddy proxy<br/>chats, desk, test hooks, webhook"]
        W["<b>Worker</b><br/>finds failed deliveries, reminds,<br/>finishes what was interrupted"]
        subgraph engine["Conversation engine, the same for every channel"]
            U["<b>1. Understand</b><br/>STOP first, then our rules,<br/>an LLM only if switched on, masked"]
            K["<b>2. Decide</b><br/>plain code, waits for a yes"]
            S["<b>3. Speak</b><br/>approved sentences,<br/>four languages"]
            O["<b>4. Write and prove</b><br/>one key for each decision,<br/>read back if in doubt"]
        end
        DB[("<b>Postgres 18</b><br/>state, timeline, outbox,<br/>locks, courier rate limit")]
    end

    T[("<b>Courier TMS</b><br/>the record that counts")]

    C <--> A
    D <--> A
    A --> U
    W --> U
    U --> K
    K --> S
    K -- "one transaction" --> DB
    DB -- "outbox" --> O
    O == "at most one action" ==> T
    T -. "failed deliveries" .-> W

    classDef person fill:#f2a93b,stroke:#a86a08,color:#1c1403
    classDef core fill:#0b6b4a,stroke:#06402c,color:#ffffff
    classDef part fill:#dff0e7,stroke:#0b6b4a,color:#10261c
    classDef store fill:#22463a,stroke:#0b2a20,color:#ffffff
    class C,D person
    class U,K,S,O core
    class A,W part
    class DB,T store
```

The worker asks the courier for failed deliveries itself. The courier's webhook is only a hint to look sooner. There is no message broker and no Redis. Postgres holds the queue, the locks and the courier's rate limit, so one system fewer can fail.

**The hardest moment: the courier books, and its answer gets lost.** A simple bot books twice here, or tells the customer something wrong.

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant E as Engine
    participant DB as Postgres
    participant T as Courier TMS
    C->>E: kal shaam ko bhej do
    Note over E: Rules read it, code decides
    E-->>C: Monday, evening. Is this correct?
    C->>E: haan
    E->>DB: In one transaction: the yes, the request, one key
    E->>T: Book Monday evening, key K
    T--xE: Booked, but the answer gets lost
    E->>T: The same request with the same key K
    T-->>E: The same booking, not a second one
    E->>T: In doubt: read the record
    T-->>E: Monday evening is on record
    E->>DB: Receipt for the desk
    E-->>C: Your delivery is booked
```

If our server dies at any step, the worker goes on from what Postgres holds. [ARCHITECTURE.md](ARCHITECTURE.md) has the path of a message in detail, the voice call, the data model as a diagram, and what each decision costs.

<h3 align="center" id="wireframe">The screens as a wireframe</h3>

<p align="center"><img src="docs/media/wireframe.svg" width="100%" alt="Wireframe of three screens. Try as customer: a phone chat beside the courier's record. Live desk: five numbers, search and filters, and a list with the urgent cases first. One case: the chat, the timeline and the courier's receipt side by side."></p>

<sub>The numbers are examples. The real screens are in [the pictures above](#what-it-looks-like) and on the live site.</sub>

| | Why it is there |
|---|---|
| **A** | People write as they do on WhatsApp. Nobody fills in a form |
| **B** | The bot says back what it understood, and waits for a yes |
| **C** | Whoever tries it sees the courier's own record change, and need not believe the bot |
| **D** | The first number is the work: how many customers need a person now |
| **E** | The list says in a word who has to act, and what waits for a person comes first |
| **F** | One press takes the case over, and the bot is silent until it is given back. The person can also book, correct the address or switch the payment, in the same safe way |
| **G** | The proof for the client: what was asked for, the key, and what the courier has on record |

<details>
<summary><b>Where to find what</b></summary>

| Folder | What is in it |
|---|---|
| `backend/src/secondknock/understanding` | One message in, its meaning out: STOP, address, day, yes, and an LLM for the rest |
| `backend/src/secondknock/decisions` | Pure functions without network or clock: the next state, the replies, the courier actions |
| `backend/src/secondknock/replies` | Every approved sentence, in four languages and two tones |
| `backend/src/secondknock/outbox`, `tms` | One key for each decision, retries, the shared limit, and the proof |
| `backend/src/secondknock/ingest`, `workers` | Finds failed deliveries; reminders, handovers and unfinished work |
| `backend/src/secondknock/channels`, `voice` | Telegram, and the call in the browser |
| `backend/evals` | The conversations, the scorer, every run, and [what they do not show](backend/evals/README.md) |
| `backend/tests` | Against a real Postgres and a courier simulator that loses answers |
| `frontend` | The website and the desk. [DESIGN.md](frontend/DESIGN.md) explains how to change the look |
| `deploy` | One server with one command, backup, restore, and a test of the whole stack |
| `film` | [The film as source](film/README.md), with its own music |

</details>

<h2 align="center" id="check-every-number-yourself">Check the numbers yourself</h2>

You need Docker. Clone the repository and run the commands from its folder. The first run also downloads what it needs.

| Number | Command |
|---|---|
| All backend tests, with a Postgres of their own | `docker compose -f compose.dev.yaml run --rm dev uv run pytest -q` |
| All website checks: lint, types, unit tests, build, browser tests | `docker compose -f compose.dev.yaml run --rm web sh -c "npm ci && npm run check"` |
| 216 of 296, and the zeros beside it | `docker compose -f compose.dev.yaml run --rm dev uv run python -m evals.run` |
| 1,480 of 1,655 on Set C, 2,786 of 3,269 on Set D | The same, with `--sets c --runs 1` or `--sets d --runs 1` |
| No personal data in what an LLM would receive | The same, with `--drill` |
| The same results while the courier fails | The same, with `--faults` |

Set A is the client's own data, so it is not in this repository. Without it you see Set B alone, with 932 writes and 880 bookings and changes. [The evaluation notes](backend/evals/README.md) say how to add Set A. [Every pull request and every push to `main`](.github/workflows/ci.yml) runs all tests, except the one that needs the client's data, and starts the whole production stack once.

About 1,750 test functions in Python, 220 for the website's code and 120 in a real browser. Many run with a table of cases or with generated input, so one full run executes more than 19,000. Those are executions, not 19,000 written tests. They run against a real Postgres and a courier simulator that loses answers, fails before or after the write, and limits calls.

<h2 align="center" id="set-it-up">Set it up</h2>

| You want to | Do this |
|---|---|
| **See it on your own computer** | `docker compose -f compose.demo.yaml up --build --detach --wait`, then http://localhost:8080. No account, no key |
| **Run all the tests** | The commands are [above](#check-every-number-yourself) |
| **Start the whole stack once, on Linux** | `bash deploy/stack-test.sh`. It makes throwaway secrets, releases, checks and cleans up |
| **Run it on your own server** | Prepare an Ubuntu server, fill in the settings, then `bash deploy/release.sh "$HOST"`. [Step by step](docs/deploy.md) |
| **See every setting** | [.env.example](.env.example). A test fails if it and the code differ |
| **Use it for your shop** | Your brand, sentences, courier, channel or language: [docs/adopt.md](docs/adopt.md) |
| **Know what to do when it goes wrong** | [The day the client says "you booked the wrong day"](docs/runbook-wrong-reschedule.md) |

<h2 align="center" id="what-is-built">The brief, point by point</h2>

| Brief | What is built | Where to look |
|---|---|---|
| M1 Discovery note | Done | [docs/discovery.md](docs/discovery.md) |
| M2 TMS integration | Done: polling, with the webhook as a hint, retries with backoff, 30 calls a minute shared by all processes, pages, idempotent writes, each proved by the courier's answer or by reading its record | `backend/src/secondknock/tms`, `outbox` |
| M3 Conversation agent | Done: an opening for each failure reason, also for "I never ordered this", four languages, new slot, address with pincode check and landmark, prepaid, return, one confirmation, one reminder, polite close | `understanding`, `decisions`, `replies` |
| M4 Write-back and timeline | Done: the timeline cannot be edited, not even by our own app | [Desk](https://secondknock.indiasouthcentral.cloudapp.azure.com/login), one conversation. Login `agent`, password `second-knock-desk` |
| M5 Console | Done: live list with filters, chat, takeover, metrics, CSV export | Desk, Metrics |
| M6 Safety | Done: masked prompts and logs, no promises, STOP | [SECURITY.md](SECURITY.md) |
| G1 Evaluation | Done: 279 client conversations and 296 of our own are scored, by reading the courier's record. ₹ per rescue has its formula beside it | Quality page, Metrics page, [the notes](backend/evals/README.md) |
| G2 Settings for each brand | Done: a neutral or a warm tone in each language, allowed actions, languages, limits | Settings page |
| Test hooks | Done, at the exact addresses: `POST /api/eval/conversations` with `{"awb", "tms_api_key"}`, then `POST /api/eval/conversations/{id}/messages` with `{"text"}`. Both answer with `messages`. These conversations belong to your courier key, so the demo desk does not show them | [The test](backend/tests/integration/test_eval_api.py) |
| Walkthrough | [A wrong reschedule, explained to the client](docs/runbook-wrong-reschedule.md#3-tell-the-client), [the price of each decision](ARCHITECTURE.md#main-decisions-and-what-they-cost), [week 1](docs/discovery.md#success-metrics) | The links |
| Bonus: pincode check | Done | Write an address with a pincode in the chat |
| Bonus: Hindi and Tamil script | Done | Write in either script |
| Bonus: voice call | Live, in the browser, in English, Hindi and Tamil. [23 of 23](backend/evals/README.md#the-voice-call) invented answers, spoken by a computer voice, were understood as meant. Not yet measured with real callers | "Try as customer", then "Do not reply, and let it call me". If that button is missing, today's budget for calls is used up |

<h2 align="center" id="beyond-the-brief">Beyond the brief</h2>

The brief asks for a bot that agrees a new delivery and books it. A pilot also has to survive bad networks, angry customers and a desk with a phone in its hand. So these came on top:

| What | Why the client needs it | Try or read it |
|---|---|---|
| **A receipt for every change** | When a customer says "I never agreed to that", the desk needs an answer in seconds: whose word, which key, what the courier confirmed | Desk, one conversation, "Decision receipts" |
| **The desk acts, with the same proof** | Customers also phone. Staff book, correct an address, switch to online payment, return or stop messages, and note why. It goes the same way as a customer's yes, with a key and a proof, and the receipt names the person | Desk, one conversation, as `agent` |
| **It asks for the missing part of an address** | "House number missing", "landmark needed" and "wrong pincode" are three questions, not one long form. The rest comes from the courier's record, and the chat never shows that record | "The address was unclear" |
| **It says whose parcel it is** | People ignore messages from strangers. The first line names the shop and the cash to pay. It never says what is inside | Any first message |
| **It hears the other stories** | "I already have it", "I have paid" and "wrong number" must not become a booking. A person gets the case, with that reason on top | Write `mujhe mil gaya hai` |
| **A real messenger** | The same conversation goes on in Telegram, on your own phone. Web page, desk and Telegram stay in step | The button "Continue in Telegram" in the chat |
| **Customer data has an end date** | India's data protection act (DPDP, 2023) asks for deletion once the purpose is over. After 90 quiet days, or earlier when a customer asks and an administrator runs the delete command, texts, name and address are overwritten in every table. A STOP still holds afterwards | [SECURITY.md](SECURITY.md) |
| **It can be yours** | Another courier is one class with five methods. Another channel is a small module of its own, and the conversation engine does not change. Tone, languages, limits and allowed actions are settings for each brand. One command starts all of it on a laptop | [docs/adopt.md](docs/adopt.md) |

<h2 align="center" id="ai-usage-log">AI usage log</h2>

**How I worked:** I led this project, with Claude Code (Anthropic) as my pair programmer. I set the goals, made the decisions below, judged the results on the running product, and sent back what was not good enough. Claude Code did most of the typing, often with several agents side by side: research, design drafts, code, tests, documents and the film.

**What I decided:** that code and not the LLM takes the decision; what is built and in which order; the name, the licence and the server; the look, after I had turned down the first design; that every number here must be measured, and on thousands of customers harder than our first ones; and which version goes live. I also set up the server, the accounts and the keys.

**Other AI models:** one wrote the conversations of Set B. Gemma 4, Qwen 3.8, gpt-oss-120b and Sarvam 105B wrote the customers of Set C and read each other's. The 320 recordings of the voice call are a computer voice by Sarvam AI.

**Where AI was wrong, and how it came out**

| What happened | How we noticed |
|---|---|
| Rules that scored 98.6% on the client's conversations got 46.6% on new ones | We locked a second set before tuning. Without it, this page would have said 98.6%. After a round of practice on other conversations, the locked set gave 73.0% |
| The first STOP rules missed two customers of Set B, who then got one more message | The safety gate "messages after STOP" counted them. A missed STOP is a legal problem, so the rules were widened the same day, and the evaluation log says why |
| All safety counts were 0 on Sets A and B, and we believed them | Models of four other makers wrote 3,294 more customers. In the half that nobody read, 2 of 18 STOPs were missed. We wrote down 397 ways to say STOP, and one in four of the English ones was missed too. They are tests now |
| With more than 8,000 green tests, "ok morning bhejo" still booked the evening: "ok morning" counted as a greeting, and "bhejo" as a yes | We sent about 32,000 invented answers to our own questions and looked for actions that nobody had asked for. 321 of them are tests now |
| To "The parcel will be returned. Is this correct?" the answers "please cancel the return" and "no i want it" sent it back. "No the address is wrong" booked a delivery | Every set was green. So we typed about 1,600 everyday answers ourselves and gave them to our own questions. People type no comma, and "no this is wrong" sounded like "no problem" to a rule. Every wrong one is a test now, with several hundred more of its kind |
| "Flat 302, Andheri East pe bhej do" was saved without Andheri East, and "Budhwar Peth" became "Peth", because Budhwar is Wednesday | We put 232 well-known areas of ten cities into ordinary sentences. More than half came out wrong. Now all are right |
| The live desk stayed almost empty: our polling started nobody from the courier's real list, although every test passed | The rows of the real list do not say that they are open, and our courier simulator did say it. Corrected to answer like the real one, it made 26 tests fail at once. The check after each release now reads the real list too |
| Once polling worked, the live desk filled within minutes with customers who would never answer, and the median time until contacted said 14 hours | We looked at the live desk after the release, and not only at the checks. The sandbox had invented those failures and their times. Simulated customers now play them, with their label, and the two times leave them out |
| The courier's sandbox refused every write for more than eleven hours on 26 December. "Try as customer" did not start for new visitors: it asks the sandbox for a new failed delivery, and that is a write | We tried the live page. Our tests knew one lost answer at this point, but not hours of refusals. Now the page takes a failed delivery that already waits there |
| In the recorded Hindi sentences, the day numbers "1" and "3" could not be understood | We let the speech recogniser listen to every day number inside a spoken date. Those two were made again from the written words |
| The recorded Hindi voice asked callers to "write yes", and a sentence joined from several recordings had long holes in it | We cut a real call into the film. The tests had compared the words with the screen, where "write" is right, and nothing had looked at the silence. Both are corrected |
| The evaluation accused the bot of two bookings without a yes | Reading both by hand: each was a misspelt yes. The check was wrong, not the bot, and the evaluation log says so |
| A browser test counted the frames of an animation. It passed on my computer and failed on GitHub, which has no graphics chip | It had found something real: on such a computer the story did not start. It now plays on a still picture |

**Where the product uses AI:** to label a masked message that our rules cannot read, and to turn speech into text in a call. **Where it does not, on purpose:** STOP, addresses, the yes, dates, every decision, and every sentence a customer reads.

<h2 align="center" id="known-limits">Known limits</h2>

- One server, and the backups are on it too.
- An unusual sentence often needs a second question. See the numbers above.
- In one of 148 check answers, a Tamil wish for a change is still read as a yes. We have not found the cause: these answers are for counting only, and 93 Tamil sentences of the same kind that we wrote ourselves come out right.
- Hindi and Tamil sentences were not yet approved by a native speaker.
- A voice call rings in the browser page. There is no phone line. How well it understands real callers and street noise has not been measured yet. The caller's sound goes to Sarvam AI to become text. We keep no recording. Sarvam may keep one, and the page says so before the call.
- No two-factor login yet.
- The cost for each rescue uses an assumed price for hosting, and WhatsApp's list price for messages. The Metrics page shows the formula.

<h2 align="center" id="licence">Licence</h2>

[PolyForm Noncommercial 1.0.0](LICENSE.md). You may read, run and evaluate the code. Commercial use needs permission from the author.

The map uses boundaries by [DataMeet](https://github.com/datameet/maps) (CC BY 4.0).
