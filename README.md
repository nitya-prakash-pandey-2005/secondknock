# SecondKnock

A cash-on-delivery parcel could not be delivered. SecondKnock writes to the customer in English, Hindi, Hinglish or Tamil, agrees a fix in a short chat, and records it with the courier. A person can watch and take over at any moment.

**One customer decision, at most one courier action, with proof.**

**Live:** https://secondknock.indiasouthcentral.cloudapp.azure.com

## Look around in three minutes

1. **Be the customer.** Open [Try as customer](https://secondknock.indiasouthcentral.cloudapp.azure.com/try), pick a reason and a language, and write as you would on WhatsApp: `kal shaam ko bhej do`, then `haan`. Beside the chat you see what the courier has on record.
2. **Be the desk.** Open [Sign in](https://secondknock.indiasouthcentral.cloudapp.azure.com/login). "Continue as a guest" needs no login and is read-only. To take a conversation over, use a demo login:

   | Login | Password | May |
   |---|---|---|
   | `agent` | `second-knock-desk` | Take over, write to customers, give back |
   | `admin` | `second-knock-admin` | Also change the brand's settings |

3. **Follow one parcel.** Open your own conversation at the desk. Each courier action has a receipt: the customer's words, what we asked, the yes, the key, and the courier's confirmation.

Customers with the label "simulated" are scripted: nobody real stands behind the failed deliveries of the sandbox, and the demo should not be empty. The courier is the client's sandbox. It is a web chat in WhatsApp's style and not WhatsApp itself: that needs the client's business account.

## What is built

| Brief | What | Where to look |
|---|---|---|
| M1 Discovery note | Done | [docs/discovery.md](docs/discovery.md) |
| M2 TMS integration | Done: retries with backoff, 30 calls a minute shared by all processes, pages, idempotent writes proved by reading back | `backend/src/secondknock/tms`, `outbox` |
| M3 Conversation agent | Done: an opening for each failure reason, four languages, new slot, address with pincode check and landmark, prepaid, return, one confirmation, one reminder, polite close | `understanding`, `decisions`, `replies` |
| M4 Write-back and timeline | Done: the timeline cannot be edited, not even by our own app | Desk, one conversation |
| M5 Console | Done: live list with filters, chat, takeover, metrics, CSV export | Desk, Metrics |
| M6 Safety | Done: masked prompts and logs, no promises, STOP | [SECURITY.md](SECURITY.md) |
| G1 Evaluation | Done: 300 client conversations and 300 of our own, with ₹ per rescue | [backend/evals](backend/evals/README.md), Quality page |
| G2 Settings for each brand | Done: tone, allowed actions, languages, limits | Settings page |
| Bonus: pincode check | Done | Write an address with a pincode in the chat |
| Bonus: Hindi and Tamil script | Done | Write in either script |
| Bonus: voice call | Live, in the browser, with 320 recorded sentences in English, Hindi and Tamil. 23 of 23 invented answers, spoken by a computer voice, were understood as meant. Not yet measured with real callers | "Try as customer", then "Do not reply, and let it call me" |

## How well does it work?

Measured on whole conversations against a simulated courier, by reading what the courier has recorded afterwards. Rules only, without an LLM, commit `5e91d8a`, 4 runs with the same result:

| Set | Right from start to end | Double bookings | Bookings without a yes |
|---|---|---|---|
| Set A: the client's conversations | 279 of 279 (100%) | 0 | 0 |
| Set B: 300 hard ones, locked before the rules were tuned | 213 of 296 (72.0%) | 0 | 0 |

**Please read both lines together.** The first shows that known cases stay solved. The second is the honest one for new customers. It was 138 of 296 (46.6%) on 24 December. Then we practised on other invented conversations, and nobody opened Set B for that.

Of the 83 that are still wrong, 49 miss an action, mostly because the bot asked again and the conversation ended there. 23 end with a wrong detail or action, 19 of these in the first line or landmark of an address. The customer had seen exactly that and said yes, but a careless yes is still a wrong van, so this is what we would work on next. The other 11 got a wrong kind of reply. An AI model wrote Set B, and native speakers have not checked it. [The evaluation notes](backend/evals/README.md) have the method, the limits and every run.

**"Rescue booked" is not "delivered".** The sandbox never reports a delivery, so we never claim one.

## How it works

Rules and an LLM **understand**, code **decides**, approved templates **speak**. The LLM sees masked text only, and only when our rules cannot read a message. It cannot book, promise or write to a customer. A booking is saved before it is sent, each retry repeats the same key, and it is believed only when the courier shows it.

[ARCHITECTURE.md](ARCHITECTURE.md) has the diagram, the data model and the trade-offs.

## Run it yourself

You need Docker.

```bash
# All backend tests, with a Postgres of their own
docker compose -f compose.dev.yaml run --rm dev uv run pytest -q

# All website checks: lint, types, unit tests, build, browser tests
docker compose -f compose.dev.yaml run --rm web sh -c "npm ci && npm run check"
```

[docs/deploy.md](docs/deploy.md) puts it on a server with one command. Settings come from environment variables only, and [.env.example](.env.example) lists each of them.

| Guide | For |
|---|---|
| [docs/adopt.md](docs/adopt.md) | Your own shop, sentences, courier, channel or language |
| [docs/runbook-wrong-reschedule.md](docs/runbook-wrong-reschedule.md) | The day the client says "you booked the wrong day" |
| [frontend/DESIGN.md](frontend/DESIGN.md) | Changing the look |

## Tests

About 1,370 test functions in Python, 160 for the website's code and 90 in a real browser. Many run with a table of cases or with generated input, so one full run executes about 9,800. Those are executions, not 9,800 written tests.

They run against a real Postgres and a courier simulator that loses answers, fails before or after the write, and limits calls. Some kill the process between two steps and check that the work still ends right. [Every push runs all of them](.github/workflows/ci.yml), and starts the whole production stack once.

## AI usage log

**Tool:** Claude Code (Anthropic), for almost all of the typing: research, design drafts, code, tests and documents, often with several agents side by side.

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
| The evaluation accused the bot of two bookings without a yes | Reading both by hand: each was a misspelt yes. The check was wrong, not the bot, and the evaluation log says so |
| A browser test counted the frames of an animation. It passed on my computer and failed on GitHub, which has no graphics chip | It had found something real: on such a computer the story did not start. It now plays on a still picture |

**Where the product uses AI:** to label a masked message that our rules cannot read, and to turn speech into text in a call. **Where it does not, on purpose:** STOP, addresses, the yes, dates, every decision, and every sentence a customer reads.

## Known limits

- One server, and the backups are on it too.
- An unusual sentence often needs a second question. See the numbers above.
- Hindi and Tamil sentences were not yet approved by a native speaker.
- A voice call rings in the browser page. There is no phone line. How well it understands real callers and street noise has not been measured yet.
- No two-factor login and no automatic deletion of old customer data yet.
- The cost for each rescue uses an assumed price for hosting. The Metrics page shows the formula.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md). You may read, run and evaluate the code. Commercial use needs permission from the author.

The map uses boundaries by [DataMeet](https://github.com/datameet/maps) (CC BY 4.0).
