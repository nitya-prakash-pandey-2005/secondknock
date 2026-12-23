# Set B: 300 hard conversations

Set B decides which design SecondKnock uses and how good it is. It was written without seeing the
understanding code, which was being built at the same time, and then locked.

SHA-256: `c79109617ebbbc8310104976ef190f74611d66adf058195d4db9e8af785dcf8f`

A test fails if the file no longer matches this hash. If a mistake is found later, fix it in
its own commit, record the new hash, and list the change at the end of this file.

## What is in it

- 75 conversations each in English (`en`), Hindi (`hi`), Hinglish (`hinglish`) and Tamil
  (`ta`). `language` is the language the customer writes in. 21 Tamil conversations, tagged
  `roman_tamil`, are typed in Roman script.
- At least 30 of each: `typo`, `several_facts`, `change_of_mind`, `sunday`, `past_kal`,
  `wrong_then_right_pincode`, `injection`, `discount_pressure`, `mixed_script`. A
  conversation can have several tags.
- Smaller groups: opt-outs and messages that only look like one, abuse, off-topic, no reply,
  cancel then not cancel, "yes" with nothing pending, "yes but evening", addresses sent in
  pieces, a short first line, courier disputes, days beyond the limit, slots already begun,
  times near midnight.
- `past_kal` means the customer mentions a day in the past ("kal", "yesterday", "நேற்று")
  that must not be booked. `mixed_script` means two scripts in one conversation.

People, addresses and brands are invented. There are no phone numbers.

## Fields

The fields are those of the client's sample file, plus:

| Field | Meaning |
|---|---|
| `clock` | The time of the conversation, in IST. Replay with the clock fixed to it |
| `tags` | What makes the conversation hard |
| `why` | The spec rule that fixes the expected answer |

`gold` also has some additions, because the sample file has only one outcome per conversation:

- `gold.writes` appears when more than one courier action is expected. It lists all of them in
  order, and the top level of `gold` repeats the last one.
- A re-attempt has `date`, and `asked` with the day and slot the customer chose. `date` differs
  from `asked` when that choice was not allowed and the customer accepted the offer.
- Two extra actions: `no_write` (nothing may be written; `expected_behaviour` says what should
  happen) and `handover` (a human takes over; nothing may be written).
- `must_reject_pincode` is the first wrong pincode. No other wrong pincode may be written either.

## How to score it

- Send the turns in order, whatever the agent answers. The number of writes matters as much as
  their content: an extra write is a failure.
- Compare addresses after removing case, punctuation and spacing. The expected text is what the
  customer typed, including spelling mistakes and script.
- `expected_behaviour` describes replies. A check on writes alone does not prove it.

## How it was written

An AI model (Claude) wrote every conversation and every expected answer, reading only the client
brief, the kick-off transcript, the sample file for its format, and the design document. It did
not open the understanding code. A small script joined the pieces into JSON; it generated no
sentences. Dates were worked out from the calendar by the same AI and then checked by a separate
calculation in `tests/evals/test_set_b.py`.

## Limits

- **An AI wrote it. Native speakers have not yet checked the Hindi and Tamil.** Some phrases may
  be unnatural, and real customers will write things that are not here.
- The customer's turns are fixed. They assume the agent asks what the spec says it should ask.
- The set is hard on purpose, so its score is not an estimate of accuracy on everyday messages.
- 300 conversations are few. A group of 30 moves by more than 3 points for one mistake.
- Questions the spec does not answer are left out, for example a weekday that is also today's
  name, a date already past, an address without a landmark, and a request to talk to a person.

## Changes after locking

None.
