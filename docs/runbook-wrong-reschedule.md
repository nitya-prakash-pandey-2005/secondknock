# Runbook: "You booked the wrong day"

For the person on call when the client's head of operations says that a customer got a delivery they did not ask for. Aim: a first answer in 10 minutes, the parcel fixed in 30.

## 1. First minute: fix the parcel, not the blame

Open **Live desk**, search the shipment number, and press **Take over**. The bot is now silent for this customer. Then read what the courier shows right now: the desk has it beside the chat.

If the van has not left, agree the right day with the customer and book it. If it has, call the courier hub.

## 2. Five minutes: find out which of four things happened

Read the **timeline** from the bottom up. Each booking has a receipt: the customer's words, who understood them (our rules or the LLM), what we asked, the yes, the key, and the courier's confirmation.

| What you see | What happened | Whose mistake |
|---|---|---|
| We asked "Saturday, evening?", the customer said yes, the courier confirmed Saturday | The customer agreed to it, or misread it | Nobody's, but ask whether our sentence was clear |
| The question shows another day than the customer wrote | **We misunderstood.** The customer said yes without noticing | Ours |
| The receipt shows one day, the courier another | The courier changed it after confirming | The courier's. The receipt is the proof |
| Two bookings with two different keys | Two decisions, for example a change of mind. Read the message before the second one | Look closer |
| Two bookings with **one** key | This must not be possible | Ours, and serious. Go to step 4 |

## 3. Tell the client

Say it plainly, in this order: what the customer got, why, whether others are affected, what we did.

> The customer wrote "parso shaam", which means the day after tomorrow. We read it as tomorrow, asked "Friday evening?", and got a yes. So the yes was real, but our question was wrong. The booking is now Saturday evening, and the customer knows. I am checking every message with "parso" from this week and will tell you by 4 pm how many there are.

Do not say "the AI did it". We chose the rule, so it is our mistake. Do not promise money: the brand decides that.

## 4. Is it one case or many?

1. In **Metrics**, export the courier actions of the last 7 days as CSV. Look for customers who changed their booking within an hour: a wrong first booking looks like that.
2. If the cause can hit others today, stop it: in **Settings**, switch off "New delivery attempt" for the brand. New requests then go to the desk. Nothing is lost, and STOP keeps working.
3. If the server itself does wrong things, go back to the release before: `bash deploy/release.sh "$HOST" rollback`.

## 5. Make sure that it cannot come back

1. Write the customer's exact words as a test, without personal data, with the right day. It must fail first.
2. Fix the rule. Run the whole evaluation: a fix for one phrase often breaks another.
3. Release, switch the action on again, and write one line to the client: the cause, the number of customers, the test that now guards it.

## What we measure so that we hear it before the client does

- Bookings changed by the customer within an hour, by language.
- Customers who take a yes back.
- Questions that the bot had to ask twice.
- Difference between receipt and courier. This must be 0.
