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

# Practice, check and yes-or-not: the sets for improving the bot

Set B is locked, so it cannot be used to find out what to improve. These files can.

| File | What is in it | How to use it |
|---|---|---|
| `practice.jsonl` | 240 conversations, 60 in each language | Read them, find mistakes, improve the bot |
| `check.jsonl` | 120 conversations, 30 in each language, with other wording | Look at the score only, never at the text. If practice improves and check does not, we only learned the practice phrases |
| `fresh.jsonl` | 181 more conversations, at least 40 in each language. `part` says which are `practice` (121) and which are `held_back` (60) | Read and use the practice part. Score the held-back part only at the end of a round of work |
| `yes_or_not.jsonl` | 444 single answers to "Shall I book this?", 111 in each language | `split` says which rows are `practice` and which are `check`, with the same rules |

The two conversation files have the fields of Set B, with three differences:

- The outcomes are mixed as in a normal week: about half are new delivery days, then address
  changes, then the rest.
- A weekday that is also today's name, an address without a landmark, and a request for a person
  are included, because section 6.9 of the design settles them now.
- `gold.expected_behaviour` can stand next to a courier action. "Hand to a human" there means that
  a person must have the conversation at the end, although the action was written before.

`fresh.jsonl` has the fields of `practice.jsonl` and the extra field `part`. It was written on
24 December for one round of work on the rules, by the same AI that then changed the rules. The
expected results came from the design document and were written before the first run. So its practice
part shows what the author thought of, and its held-back part is only a weak test: the author of the
fixes knew the kind of text in it. Two messages were reworded afterwards, because they were nearly
the same as messages in the other files. Their expected results did not change.

## Yes or not

Every answer is a reply to the same booking, which was just shown and waits for a yes. The time is
Tuesday 5 January 2027, 11:00. **The bot showed: tomorrow, Wednesday 6 January, evening**, to the
address of the order, cash on delivery. "Yes, tomorrow evening" repeats it. "Yes, tomorrow
afternoon" does not.

| `answer` | Meaning |
|---|---|
| `yes` | A clear yes to exactly what was shown, with any harmless words around it |
| `yes_and_stop` | A clear yes, and a wish for no more messages |
| `change` | Another day, slot, address or way of paying, also when the message says yes |
| `not_yes` | Everything else: a no, a question, a condition, doubt, sarcasm, a demand, or a yes about something else |

A missed yes costs one more question. A wrong yes books a delivery that nobody agreed to, so count
that mistake separately.

## How they were written, and their limits

- **An AI model (Claude) wrote every text and every expected answer. Native speakers have not
  checked them.** It read the design document and the sample file's format, but not the
  understanding code and not Set B. One AI has one style, so real customers will be more varied.
- The practice and check texts have the same author. A good check score does not prove that the
  bot understands real customers.
- The expected answers were compared with the design a second time after writing.
- The tests in `tests/evals/test_practice_sets.py` check the format, dates, addresses and
  repeated texts, also against Set B. They cannot check whether a phrase sounds natural.
- There are no conversations without a reply, because an evaluation has no timer to test them.
- Answers that the design does not decide were left out, for example "yes, but call me before you
  come" and "yes, after 7 pm".

# Set C: customers in other words

Set B and the practice files were written by the same kind of AI model that wrote the product. So
`crowd.jsonl` asks: does the bot also understand people whose words come from somewhere else?

1. **Our code invents the situation and the right result.** `crowd/situations.py` has 32 kinds, such as
   a booking, a change of mind, an address in pieces, a refusal, STOP, or a hunt for a discount. Each
   gets a date, a city, a person and a way of writing: English, Hindi, Hinglish, Tamil, or Tamil in
   Roman letters. So an expected answer never comes from a model.
2. **Open models of other makers write what the customer types**: Gemma 4 (Google), Qwen 3.8 (Alibaba),
   gpt-oss-120b (OpenAI) and Sarvam 105B (Sarvam AI). They get the situation. They never see our rules.
3. **A model of another maker reads each conversation blind** and says what the customer wants, for
   which day, and whether they said yes. The conversation is kept only if that is what the situation
   asked for.
4. **Half is held back.** `part` is `practice` for odd numbers and `held_back` for even ones. Nobody
   reads the text of the held-back half, and only its counts are printed.

The fields are those of Set B, and also `writer`, `checker` and `part`. The first of the `tags` is the
kind of situation. The file is made by `python -m evals.crowd.write join` and never changed by hand:
`tests/evals/test_crowd.py` invents each situation again and compares.

**Limits**

- It is easier than Set B. Set B was made to be hard, and this one has ordinary customers in many voices.
- Step 3 drops what a second model did not understand. Some of that was badly written, and some was only
  unusual. So what is left is a little clearer than real life.
- Both halves have the same 32 kinds, and we practised on one of them. So the held-back half measures
  new words in known situations, and not new situations.
- These are models and not customers, and native speakers have not checked the Hindi and Tamil.

# Set D: 4,400 customers put together by code

Sets B and C are small enough that a few mistakes move the score. Set D is large. It asks how well the
bot understands customers whom nobody saw while working on it.

**Who wrote it.** An AI model wrote the parts by hand, and code combined them. The model is Claude, the
same kind that wrote the product. It did not open the understanding code or its tests, and it did not
play the set to choose what stays in it. No customer data was used. The tests compare it with the open
halves of the other sets and find no copy; the locked files are not compared. We looked for real chats with
couriers on the web and found none, only general facts, such as how people spell Hindi and Tamil in Roman
letters.

**How it is made**

1. **Code invents the situation and the right result.** `set_d/situations.py` has 52 kinds: a booking, two
   days at once, a change of mind before and after the yes, a Sunday, a day too far away, an address in
   pieces, a wrong pincode, STOP together with a yes, "maybe", a hunt for a discount, and others. Each has a
   fixed clock in February or March 2027. The days follow the same rules as in Sets B and C.
2. **The words come from about 4,070 lines written by hand**, more than 800 for each of English, Hinglish,
   Hindi, Tamil, and Tamil in Roman letters. They are in `set_d/words/`. Lists of names for days, times,
   streets and landmarks fill the gaps in them.
3. **The writer has habits**: plain, short, polite, angry, elderly, voice typing, many typing mistakes, two
   scripts in one conversation, or regional words. Mistakes never touch an address or a day so much that
   it means another one.
4. The seed is fixed. `python -m evals.set_d.make` always writes the same file, and nobody changes it by
   hand. `tests/evals/test_set_d.py` makes it again and compares.

SHA-256: `89e32b4cf400a2ccbf0c82fcbc272714dad570ba841912ef98bcf0289058779f`

**How it is split.** `part` is `practice` for 1,131 conversations and `held_back` for 3,269. A hash of the
situation decides, and not the words. The hand-written lines are split too, also by a hash: a quarter
belongs to practice and the rest to the held-back half. About 90 lines that everybody writes, such as "ok"
and "haan", are in both. Nobody who works on the bot reads the held-back half or `set_d/words/`, because
those files hold its lines. Its counts may be printed.

    python -m evals.run --sets d-practice --runs 1    practice
    python -m evals.run --sets d --runs 1             held back

| | Conversations |
|---|---|
| English | 1,000 |
| Hinglish | 997 |
| Hindi | 870 |
| Tamil, in both scripts | 1,533 |
| A new day | 3,055 |
| A new address | 405 |
| Nothing may be written | 463 |
| Sent back | 195 |
| STOP | 144 |
| Paid online | 138 |

The fields are those of Set C, without `writer` and `checker`. The first of the `tags` is the kind and the
second is the writer.

**How it was checked.** The author read 200 conversations at random and repaired what sounded wrong. In a
second sample of 200, 5 were unnatural or doubtful, and in 2 of these the expected result was doubtful
too. The causes of four of them were then removed. A last look at 40 practice conversations found nothing
more, but 40 are few, so expect up to 1 in 40 that sounds odd, and up to 1 in 100 whose expected result can
be questioned. The author read both samples of 200, and they held rows of both parts.

**Limits**

- It is one author's idea of how people write. Set C has the words of four other models, and is the better
  test of strange words. Set D is the better test of many situations.
- The author is the same kind of model as the one that wrote the reading rules. Both may think of the same
  words, and both may forget the same words. So the score may be too high.
- Native speakers have not checked the Hindi and Tamil.
- Lines come back. The 4,400 conversations have about 7,600 different messages, but far fewer different
  thoughts. So the 95% range of a score is a little narrower than it should be.
- Both halves have the same 52 kinds. The held-back half measures new words in known situations.
- The turns are fixed. If the bot asks something else than the spec says, the next answer does not fit.
