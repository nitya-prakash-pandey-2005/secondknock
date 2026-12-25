# Discovery note: NDR rescue pilot for Dellivery

Sources: the client brief, the kick-off call, 2,000 sample NDR events, 300 sample conversations, and calls to the TMS sandbox. An NDR is a failed delivery attempt. An RTO is a parcel returned to the seller.

## The problem in one paragraph

Customers can often fix a failed cash-on-delivery attempt with one message: a better time, a landmark, or a payment link. The pilot moves that conversation to the first 30 minutes and writes the answer into the TMS, so the courier sees it on the next run.

## Users

| Who | What they need |
|---|---|
| Customer waiting for a parcel | A short chat in their own language, a clear confirmation, and silence after STOP |
| NDR desk (40 people, led by Fatima) | Only the cases that need a person, with the reason and full history, and one click to take over |
| Head of operations (Ritu) | Rescues, time to resolve and cost per rescued shipment |
| TMS engineer (Karan) and brands | No overload, no double booking, and no promises made in a brand's name |

## Today's process

The attempt fails, a row appears in a spreadsheet, and an agent calls when they get to it. The desk reaches about 35% of customers, usually after the courier has marked the parcel for return.

## What the data says

- **87% of the sample events have a reason a chat can fix:** not reachable 38%, address problem 23%, asked for a later day 14%, no cash 12%. The other 13% refused the parcel.
- **Address problems are three problems:** pincode mismatch (176), house number missing (151) and landmark needed (135). The agent asks only for the missing part.
- **31% of events have no preferred language,** so the agent must detect it from the reply.
- **Half are already second attempts,** so the first message has to count.

## Success metrics

| Metric | Today | Target in 4 weeks | How we measure it |
|---|---|---|---|
| RTO rate, pilot brands | 31% | below 24% | Returned / shipped, by brand and week, against a comparison group |
| Re-attempt success | not given | above 70% | Delivered / re-attempts booked by us |
| Median time to resolve | not given | under 2 hours | From failed attempt to outcome confirmed in the TMS |
| First message within 30 minutes | not given | every reachable NDR | From failed attempt to message sent |
| Cost per rescued shipment | not given | below ₹10 | (AI + messages + hosting) / rescues |
| Double bookings, messages after STOP, money promises | unknown | 0 | Every case is investigated |

**What this build can prove.** The sandbox never reports a delivery. So we count a "rescue booked" when the TMS confirms a new attempt, and we never call it a delivery. The first two rows need live data.

**Comparison group.** Some parcels arrive on the second attempt without any help. We propose leaving a random 10% of cases with today's process, so the pilot claims only what it caused.

## Scope

**In:** web chat in English, Hindi, Hinglish and Tamil; a new slot, corrected address with pincode check, switch to prepaid, return, and opt-out; one reminder, one automated call if calls are on, then the desk; verified write-back with a timeline; a console with takeover and metrics; settings per brand.

**Out, and why:**
- **Live WhatsApp:** needs the client's business account and approved templates.
- **Taking payments:** the TMS already sends the payment link.
- **Free-form AI replies:** the AI only helps to understand messages. Every sentence a customer sees comes from an approved list, because an invented discount has already cost this client money.

**If time runs short,** we protect correct write-backs, STOP and the desk's takeover first. Voice calls and extra charts go first.

## Risks

| Risk | What we do |
|---|---|
| The TMS does the work but its reply is lost, and a retry books twice | One key per customer decision, repeated on every retry. If the answer is lost or different, we read the TMS record. If that is still unclear, the desk decides |
| The TMS limit of 30 calls a minute | One shared limiter, with 10 calls kept free for live chats. At about four calls a case, one key handles at most seven cases a minute, by calculation |
| A phone number or address reaches an AI provider | Addresses are read on our server only. Everything else is masked and checked before it leaves |
| The agent misunderstands and books the wrong day | It repeats the exact date and slot and waits for a yes. The receipt shows the customer's words beside the booking |
| Hindi or Tamil sounds wrong | A native speaker approves every sentence before launch |

## Questions for the client

1. **What is the RTO rate a share of?** The brief says 18% of cash-on-delivery shipments fail the first time, but RTO is 31%. A return normally follows a failed attempt, so the two numbers cannot share one base. The target depends on the answer.
2. **May we message at night?** "Within 30 minutes" is a bad idea at 2 am. We suggest a contact window for each brand.
3. **Does STOP cover the person or the parcel?** We assume the person.
4. **How many NDRs a day, and how many attempts are allowed?** This decides whether one TMS key is enough.
