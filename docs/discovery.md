# Discovery note: NDR rescue pilot for Dellivery

Sources: the brief, the kick-off call, 2,000 sample events, 300 sample conversations and the TMS sandbox. An NDR is a failed delivery attempt. An RTO is a parcel returned to the seller, which costs the brand ₹150 to ₹200.

## Users and today's process

The attempt fails, a row appears in a spreadsheet, and one of 40 people calls when they get to it. They reach about 35% of customers, usually too late. Often one answer would have been enough: a better time, a landmark, or online payment.

- **Customer:** a short chat in their language, a clear confirmation, silence after STOP.
- **NDR desk (Fatima):** all conversations on one screen, urgent ones first, one click to take over.
- **Head of operations (Ritu):** how many were rescued, how fast, at what cost.
- **TMS engineer (Karan) and the brands:** no overload, no double booking, no promise in a brand's name.

## What the data says

- **87% of the sample events have a reason that a chat can fix:** not reachable 38%, address problem 23%, asked for a later day 14%, no cash 12%. The other 13% refused, and half of these say that they never ordered it.
- **Address problems are three problems:** pincode mismatch (176), house number missing (151), landmark needed (135). We ask only for the missing part.
- **31% have no preferred language.** We start with the city's usual one, then follow the reply.
- **Half are already second attempts,** so the first message has to count.

## Success metrics

| Metric | Today | Target in 4 weeks | How we measure it |
|---|---|---|---|
| RTO rate, pilot brands | 31% | below 24% | Returned / shipped, against a control group |
| Re-attempt success | not given | above 70% | Delivered / re-attempts we booked |
| Median time to resolve | not given | under 2 hours | Failed attempt to confirmed TMS write |
| First message | not given | within 30 minutes | Failed attempt to message sent |
| Cost per rescued shipment | not given | below ₹10 | (AI + messages + calls + hosting) / rescues |
| Double bookings, messages after STOP, money promises | not given | 0 | Every case is investigated |

With hosting at ₹50 a day, ₹10 needs about six rescues a day, by calculation. The sandbox never reports a delivery, so the first two rows need live data. We count a "rescue booked" when the TMS confirms a new attempt.

**Week 1:** one brand, with a random 10% of cases left on today's process as the control group. Each day we check the share messaged within 30 minutes, replies by language, bookings changed within an hour (a sign of our mistakes), and how long desk cases wait. A double booking or a message after STOP pauses the pilot.

## Scope

**In:** web chat in English, Hindi, Hinglish and Tamil; new slot, corrected address with pincode check, prepaid, return, opt-out; one reminder; verified write-back with a timeline; console with takeover and metrics. As an extra, one automated call.

**Out, and why:**

- **Live WhatsApp:** needs the client's business account and approved templates.
- **Taking payments:** the TMS already sends the payment link.
- **Free AI replies:** an invented discount has already cost this client money. AI may help to understand, but every sentence comes from an approved list. The price: unusual wording costs one more question.

**If time runs short,** we protect write-backs, STOP and takeover. Calls and extra charts go first.

## Risks

| Risk | What we do |
|---|---|
| A TMS reply is lost, and a retry books twice | One key per decision, the same on every retry. In doubt we read the record |
| 30 TMS calls a minute | One shared limiter, 10 calls kept for live chats: about seven cases a minute |
| Personal data reaches an AI provider | Addresses stay on our server. The rest is masked, then checked again |
| We book the wrong day | We repeat the exact date and slot, and wait for a yes |
| Hindi or Tamil sounds wrong | A native speaker approves every sentence before launch |

## Questions for the client

1. **What is the RTO rate a share of?** 18% of COD parcels fail the first time, but RTO is 31%. A return follows a failure, so these cannot share one base.
2. **May we message at night?** We suggest contact hours for each brand.
3. **You asked for one reminder, then your team. May one automated call come in between?**
4. **Does STOP cover the person or the parcel?** We assume the person.
5. **How many NDRs a day, and how many attempts are allowed?** This decides if one TMS key is enough.
