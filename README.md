<p align="center"><img src="docs/media/hero.gif" width="860" alt="A courier knocks and nobody is home. Four minutes later a message arrives. The customer answers in Hinglish, and the new delivery is booked."></p>

<h1 align="center">SecondKnock</h1>

<p align="center"><b>A failed delivery gets one message. The customer answers in their own words.<br>One yes becomes one booking, and the courier's own record proves it.</b></p>

<p align="center">
  <a href="https://secondknock.indiasouthcentral.cloudapp.azure.com/try"><img alt="Live demo" src="https://img.shields.io/badge/live-try_it_as_a_customer-1d4ed8"></a>
  <img alt="English, Hindi, Hinglish, Tamil" src="https://img.shields.io/badge/languages-English_%7C_Hindi_%7C_Hinglish_%7C_Tamil-0b1733">
  <a href="#how-well-does-it-work"><img alt="Double bookings: 0" src="https://img.shields.io/badge/double_bookings-0_in_1,832_courier_writes-0b7f58"></a>
  <a href="LICENSE.md"><img alt="Licence" src="https://img.shields.io/badge/licence-PolyForm_Noncommercial-ffb224"></a>
</p>

**Judging?** [Be the customer](https://secondknock.indiasouthcentral.cloudapp.azure.com/try) · [Look at the desk](https://secondknock.indiasouthcentral.cloudapp.azure.com/login) · [What to look at, in five minutes](JUDGES.md) · [Measured](#how-well-does-it-work) · [Check every number](#check-every-number-yourself) · [Architecture](ARCHITECTURE.md) · [AI usage log](#ai-usage-log)

Friday, 4:10 pm. A cash-on-delivery parcel is at the door of flat 302, and nobody is home. Today that becomes a row in a spreadsheet. The desk reaches about **35%** of these customers, usually after the parcel is already marked for return. Yet **87%** of the failures in the client's sample have a reason that one short chat can fix.

SecondKnock writes to the customer at once, in English, Hindi, Hinglish or Tamil. It agrees a new time, a corrected address or online payment, says it back, and waits for a yes. Then it records the change with the courier, and checks that it is really there. When it is not sure, a person takes over with the whole story on one page.

> [!NOTE]
> **Real:** the website, the server, the conversations you start, and every write to the client's courier sandbox. **Invented:** the people and their parcels. Customers with the label "simulated" are scripted, so that the demo is not empty. It is a web chat in WhatsApp's style. If the server has a Telegram bot, the same conversation can go on there, on your phone. WhatsApp itself needs the client's business account.

## One yes, five bad moments

Understanding "kal subah bhej do" is the easy half. The hard half comes after the yes, when the courier does the work and its answer gets lost. A simple retry books a second visit. We tried it on the client's sandbox, and it did.

<p align="center"><img src="docs/media/one-booking.gif" width="860" alt="Left: the answer got lost, a simple retry books twice. Right: the retry repeats the same key, the courier's record is read back, and there is one booking with proof."></p>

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

## Try it in three minutes

1. **Be the customer.** Open [Try as customer](https://secondknock.indiasouthcentral.cloudapp.azure.com/try), pick a reason and a language, and write as you would on WhatsApp: `kal shaam ko bhej do`, then `haan`. Beside the chat you see what the courier has on record.
2. **Be the desk.** Open [Sign in](https://secondknock.indiasouthcentral.cloudapp.azure.com/login). "Continue as a guest" needs no login and is read-only. To take a conversation over, use a demo login:

   | Login | Password | May |
   |---|---|---|
   | `agent` | `second-knock-desk` | Take over, write to customers, act for them, see the phone number, give back |
   | `admin` | `second-knock-admin` | Also change the brand's settings |

3. **Follow one parcel.** Open your own conversation at the desk. Each courier action has a receipt: the customer's words, what we asked, the yes, the key, and the courier's confirmation.

Then try to break it: a pincode that the courier does not serve (`400001`), `refund milega kya?`, a change of mind after the yes, or `STOP`. [JUDGES.md](JUDGES.md) has more.

## What it looks like

| The customer | The desk |
|---|---|
| <img src="docs/media/chat.png" width="300" alt="A chat in Hinglish that ends with a booked delivery"> | <img src="docs/media/desk.png" width="620" alt="The desk: the chat, the courier's record, the receipt of the booking and the timeline on one page"> |

## How well does it work?

Measured on whole conversations against a simulated courier, by reading what the courier has recorded afterwards. Rules only, without an LLM, commit `08504d0`, 4 runs with the same result:

| Set | Right from start to end | Double bookings | Bookings without a yes |
|---|---|---|---|
| Set A: the client's conversations | 279 of 279 (100%) | 0 of 896 writes | 0 |
| Set B: 300 hard ones, locked before the rules were tuned | 213 of 296 (72.0%) | 0 of 936 writes | 0 |

**Please read both lines together.** The first shows that known cases stay solved. The second is the honest one for new customers. It was 138 of 296 (46.6%) on 24 December. Then we practised on other invented conversations, and nobody opened Set B for that.

<details>
<summary><b>What goes wrong in the other 83</b></summary>

49 miss an action, mostly because the bot asked again and the conversation ended there. 23 end with a wrong detail or action, 19 of these in the first line or landmark of an address. The customer had seen exactly that and said yes, but a careless yes is still a wrong van, so this is what we would work on next. The other 11 got a wrong kind of reply. An AI model wrote Set B, and native speakers have not checked it. [The evaluation notes](backend/evals/README.md) have the method, the limits and every run.

</details>

**Would an LLM help?** We measured that too, on 40 conversations of Set B: rules only 31 of 40, rules with an LLM for the rest 31 of 40, one better and one worse (the entry of 25 December in [the log of runs](backend/evals/README.md#runs-on-set-b)). So the live demo runs without one. The port for it stays, with masking and a budget.

**"Rescue booked" is not "delivered".** The sandbox never reports a delivery, so we never claim one.

## Check every number yourself

You need Docker.

| Number | Command |
|---|---|
| All backend tests, with a Postgres of their own | `docker compose -f compose.dev.yaml run --rm dev uv run pytest -q` |
| All website checks: lint, types, unit tests, build, browser tests | `docker compose -f compose.dev.yaml run --rm web sh -c "npm ci && npm run check"` |
| 213 of 296, and the zeros beside it | `docker compose -f compose.dev.yaml run --rm dev uv run python -m evals.run` |
| No personal data in what an LLM would receive | The same, with `--drill` |
| The same results while the courier fails | The same, with `--faults` |

Set A is the client's own data, so it is not in this repository. [The evaluation notes](backend/evals/README.md) say how to add it. [Every pull request and every push to `main`](.github/workflows/ci.yml) runs all tests, except the one that needs the client's data, and starts the whole production stack once.

About 1,600 test functions in Python, 200 for the website's code and 110 in a real browser. Many run with a table of cases or with generated input, so one full run executes about 14,000. Those are executions, not 14,000 written tests. They run against a real Postgres and a courier simulator that loses answers, fails before or after the write, and limits calls.

## How it works

```mermaid
flowchart LR
    Customer((Customer)) -- "kal subah bhej do" --> Understand
    Understand["Rules understand<br/>LLM optional, masked text only"] --> Decide["Code decides"]
    Decide --> Speak["Approved sentences speak"] --> Customer
    Decide -- "after the yes" --> Save[("Saved first:<br/>words, key, request")]
    Save --> Courier[("Courier")]
    Courier -- "its answer, or its record" --> Proof["Receipt"] --> Desk((Desk))
```

Rules, and if you switch it on an LLM, **understand**. Code **decides**. Approved templates **speak**. The LLM sees masked text only, and only when our rules cannot read a message. It cannot book, promise or write to a customer. It cannot make a yes on its own either: if our rules see a yes beside words that they do not know, we book only if the LLM also calls it a yes. Without an LLM we ask again.

| Guide | For |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | The diagram, the data model and the trade-offs |
| [SECURITY.md](SECURITY.md) | What we protect, and against whom |
| [docs/adopt.md](docs/adopt.md) | Your own shop, sentences, courier, channel or language |
| [docs/deploy.md](docs/deploy.md) | Your own server, with one command. [.env.example](.env.example) lists each setting of the app |
| [docs/runbook-wrong-reschedule.md](docs/runbook-wrong-reschedule.md) | The day the client says "you booked the wrong day" |
| [frontend/DESIGN.md](frontend/DESIGN.md) | Changing the look |
| [film/README.md](film/README.md) | How the film was made, with its own music |

## What is built

| Brief | What | Where to look |
|---|---|---|
| M1 Discovery note | Done | [docs/discovery.md](docs/discovery.md) |
| M2 TMS integration | Done: retries with backoff, 30 calls a minute shared by all processes, pages, idempotent writes, each proved by the courier's answer or by reading its record | `backend/src/secondknock/tms`, `outbox` |
| M3 Conversation agent | Done: an opening for each failure reason, four languages, new slot, address with pincode check and landmark, prepaid, return, one confirmation, one reminder, polite close | `understanding`, `decisions`, `replies` |
| M4 Write-back and timeline | Done: the timeline cannot be edited, not even by our own app | Desk, one conversation |
| M5 Console | Done: live list with filters, chat, takeover, metrics, CSV export | Desk, Metrics |
| M6 Safety | Done: masked prompts and logs, no promises, STOP | [SECURITY.md](SECURITY.md) |
| G1 Evaluation | Done: 279 client conversations and 296 of our own are scored, by reading the courier's record. ₹ per rescue has its formula beside it | Quality page, Metrics page, [the notes](backend/evals/README.md) |
| G2 Settings for each brand | Done: a neutral or a warm tone in each language, allowed actions, languages, limits | Settings page |
| Bonus: pincode check | Done | Write an address with a pincode in the chat |
| Bonus: Hindi and Tamil script | Done | Write in either script |
| Bonus: voice call | Live, in the browser, with 320 recordings in English, Hindi and Tamil: 150 whole sentences, and pieces such as days and months. 23 of 23 invented answers, spoken by a computer voice, were understood as meant. Not yet measured with real callers | "Try as customer", then "Do not reply, and let it call me" |

## Beyond the brief

The brief asks for a bot that agrees a new delivery and books it. A pilot also has to survive bad networks, angry customers and a desk with a phone in its hand. So these came on top:

| What | Why the client needs it | Try or read it |
|---|---|---|
| **Proof, and not only a retry** | An answer from the courier can be lost, or wrong. A change counts only when the answer shows the values we asked for. Otherwise we read the courier's record. Each change has a receipt: whose word, which key, what the courier confirmed | Desk, one conversation, "Decision receipts" |
| **The desk acts, with the same proof** | Customers also phone. Staff book, correct an address, switch to online payment, return or stop messages, and note why. It goes the same way as a customer's yes, with a key and a proof, and the receipt names the person | Desk, one conversation, as `agent` |
| **It asks for the missing part of an address** | "House number missing", "landmark needed" and "wrong pincode" are three questions, not one long form. The rest comes from the courier's record, and the chat never shows that record | "The address was unclear" |
| **It says whose parcel it is** | People ignore messages from strangers. The first line names the shop and the cash to pay. It never says what is inside | Any first message |
| **It hears the other stories** | "I already have it", "I have paid" and "wrong number" must not become a booking. A person gets the case, with that reason on top | Write `mujhe mil gaya hai` |
| **A real messenger** | The same conversation goes on in Telegram, on your own phone. Web page, desk and Telegram stay in step | The button "Continue in Telegram" in the chat. It is there only if the server has a bot |
| **A late "no" gets the truth** | "Ruko, mat bhejo" after the yes: not sent yet means dropped. Already booked means that we say so, and a person takes over | Write it right after `haan` |
| **No LLM needed** | Rules alone run the live demo, so a message costs nothing to understand and no text goes to a language model. A model can be switched on. It sees masked text only, and can never make a yes on its own | [The measurement](#how-well-does-it-work) |
| **Customer data has an end date** | India's data protection act (DPDP, 2023) asks for deletion once the purpose is over. After 90 quiet days, or earlier when a customer asks and an administrator runs the delete command, texts, name and address are overwritten in every table. A STOP still holds afterwards | [SECURITY.md](SECURITY.md) |
| **It can be yours** | Another courier is one class with five methods. Another channel is a small module of its own, and the conversation engine does not change. Tone, languages, limits and allowed actions are settings for each brand | [docs/adopt.md](docs/adopt.md) |

## AI usage log

**Tool:** Claude Code (Anthropic), for almost all of the typing: research, design drafts, code, tests, documents and the film, often with several agents side by side.

**What I decided:** that code and not the LLM takes the decision; what is built and in which order; the name, the licence and the server; that every number here must be measured; and that the first design was not good enough and had to be made again.

**Where AI was wrong, and how it came out**

| What happened | How we noticed |
|---|---|
| Rules that scored 98.6% on the client's conversations got 46.6% on new ones | We locked a second set before tuning. Without it, this page would have said 98.6%. After a round of practice on other conversations, the locked set gave 72.0% |
| The first STOP rules missed two customers of Set B, who then got one more message | The safety gate "messages after STOP" counted them. A missed STOP is a legal problem, so the rules were widened the same day, and the evaluation log says why |
| With more than 8,000 green tests, "ok morning bhejo" still booked the evening: "ok morning" counted as a greeting, and "bhejo" as a yes | We sent about 32,000 invented answers to our own questions and looked for actions that nobody had asked for. 321 of them are tests now |
| "Flat 302, Andheri East pe bhej do" was saved without Andheri East, and "Budhwar Peth" became "Peth", because Budhwar is Wednesday | We put 232 well-known areas of ten cities into ordinary sentences. More than half came out wrong. Now all are right |
| The live desk stayed almost empty: our polling started nobody from the courier's real list, although every test passed | The rows of the real list do not say that they are open, and our courier simulator did say it. Corrected to answer like the real one, it made 26 tests fail at once. The check after each release now reads the real list too |
| Once polling worked, the live desk filled within minutes with customers who would never answer, and the median time until contacted said 14 hours | We looked at the live desk after the release, and not only at the checks. The sandbox had invented those failures and their times. Simulated customers now play them, with their label, and the two times leave them out |
| In the recorded Hindi sentences, the day numbers "1" and "3" could not be understood | We let the speech recogniser listen to every day number inside a spoken date. Those two were made again from the written words |
| The recorded Hindi voice asked callers to "write yes", and a sentence joined from several recordings had long holes in it | We cut a real call into the film. The tests had compared the words with the screen, where "write" is right, and nothing had looked at the silence. Both are corrected |
| The evaluation accused the bot of two bookings without a yes | Reading both by hand: each was a misspelt yes. The check was wrong, not the bot, and the evaluation log says so |
| A browser test counted the frames of an animation. It passed on my computer and failed on GitHub, which has no graphics chip | It had found something real: on such a computer the story did not start. It now plays on a still picture |

**Where the product uses AI:** to label a masked message that our rules cannot read, and to turn speech into text in a call. **Where it does not, on purpose:** STOP, addresses, the yes, dates, every decision, and every sentence a customer reads.

## Known limits

- One server, and the backups are on it too.
- An unusual sentence often needs a second question. See the numbers above.
- Hindi and Tamil sentences were not yet approved by a native speaker.
- A voice call rings in the browser page. There is no phone line. How well it understands real callers and street noise has not been measured yet.
- No two-factor login yet.
- The cost for each rescue uses an assumed price for hosting, and WhatsApp's list price for messages. The Metrics page shows the formula.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md). You may read, run and evaluate the code. Commercial use needs permission from the author.

The map uses boundaries by [DataMeet](https://github.com/datameet/maps) (CC BY 4.0).
