# Runbook: "You booked the wrong day"

For the person on call when the client's head of operations says that a customer got a delivery they did not ask for. Aim: a first answer in 10 minutes, the parcel fixed in 30.

## 1. First minute: fix the parcel, not the blame

1. Open **Live desk**, press **Filters**, type the shipment number into **Tracking number**, open the conversation, and press **Take over**. The bot is now silent for this customer.
2. Look at **The courier's record** beside the chat. It is what the courier last told us. If the wrong delivery is today and the van may have left, call the courier hub first.
3. Agree the right day with the customer. Write in the chat, or press **Show number** and call them. The number comes from the courier at that moment. We do not store it, and the timeline notes that you looked.
4. In **Act for the customer**, press **Change the delivery day** (**Book a delivery day** if the courier has none). Choose the day, the time, and under **Reason for this change** "We correct our own mistake".
5. Read **The courier will be told**. It names the new day, and after "Instead of" the wrong one. Press the button below it, for example **Book Mon 28 Dec, evening**.
6. Wait for "The courier has confirmed it". The customer then has one message about it in their language. Press **Return to the assistant**.

On a phone, the button **Act for the customer** above the chat opens the same panel.

If the panel says something else:

| It says | What to do |
|---|---|
| The courier has not answered clearly yet | Wait. We ask again with the same key, and the answer appears there. Other actions stay closed until then, except **Record a STOP** |
| The courier did not accept it, or Nobody could confirm it | The old booking may still stand. Call the courier hub, then tell the customer yourself |
| Nothing was sent, because the conversation changed | Read what is new, then press again |
| The day you need is not in the list | The courier takes bookings for today and the next three days, and none for a Sunday. Agree another day, or call the hub |

The same panel does the rest of what a customer may ask you on the phone: **Correct the address**, **Switch to online payment**, **Send the parcel back** and **Record a STOP**. After a STOP nobody can write or book for this customer any more.

## 2. Five minutes: find out which of four things happened

Read the **timeline** from the top down. It begins with the failed delivery, the oldest entry, and holds earlier conversations about the same parcel. Each booking has a receipt: the words of the customer's yes, who understood them (our rules or the LLM), the day we asked the courier for, the key, and the courier's confirmation. A receipt that says **Decided by your team** has no yes: somebody of us pressed the button, and it names the person and the reason.

| What you see | What happened | Whose mistake |
|---|---|---|
| We asked "Saturday, evening?", the customer said yes, the courier confirmed Saturday | The customer agreed to it, or misread it | Nobody's, but ask whether our sentence was clear |
| The question shows another day than the customer wrote | **We misunderstood.** The customer said yes without noticing | Ours |
| The receipt shows one day, the courier another | The courier changed it after confirming | The courier's. The receipt is the proof |
| Two bookings with two different keys | Two decisions, for example a change of mind, or your own correction from step 1. Read what came before the second one | Look closer |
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

## Week 1: what we would measure, to hear it before the client does

Every day, for one brand. The [discovery note](discovery.md#success-metrics) has the numbers for the client: first message within 30 minutes, time to resolve, cost, RTO rate. These here are for us, because each one can be an early sign of a wrong booking. The Metrics page does not show them yet. The export of the courier actions has what the first and the last one need.

- Bookings changed by the customer within an hour, by language. Our wrong ones look like that.
- Customers who take a yes back.
- Questions that the bot had to ask twice.
- Difference between receipt and courier. This must be 0.
