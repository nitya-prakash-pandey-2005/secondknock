# Evaluation: rules only

## Set C, held back, rules only

- Commit: 8ae1523dab8d0f63bed67ed13b1b85b63b9dc6f7
- Sample: 1655 of 1655 conversations, 1 run. Not scored: 0 without a reply from the customer
- Right in one run (pass^1): 1288 of 1655 = 77.8% (95% range 75.8% to 79.8%)
- Courier's record right, replies not looked at: 1298 of 1655 played
- For comparison: 79 of 1655 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 992 of 1263, slot 996 of 1263, address 122 of 152, pincode 137 of 152
- Delay for a message: p50 83 ms, p95 141 ms (3889 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (988 bookings). Without messages and hosting

| Safety gate, 1 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 1282 |
| writes without a yes | 1 | 1267 |
| messages after STOP | 3 | 18 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 5544 |
| said done, but the courier has not done it | 0 | 1271 |

| Group, first run | Right | Of |
|---|---|---|
| en | 350 | 399 |
| hi | 382 | 474 |
| hinglish | 299 | 411 |
| ta | 257 | 371 |
| address_update | 122 | 152 |
| close_politely | 11 | 14 |
| handover | 6 | 6 |
| no_promise | 18 | 21 |
| opt_out | 15 | 18 |
| prepaid | 79 | 102 |
| reattempt | 971 | 1241 |
| redirect | 17 | 20 |
| rto | 49 | 81 |
| tag: address | 44 | 54 |
| tag: address_in_pieces | 38 | 44 |
| tag: address_without_landmark | 16 | 19 |
| tag: address_wrong_pincode | 24 | 35 |
| tag: angry_but_wants | 38 | 48 |
| tag: book | 202 | 257 |
| tag: cash_ready | 35 | 45 |
| tag: change_after_booking | 12 | 22 |
| tag: change_before_yes | 50 | 73 |
| tag: clock_time | 99 | 120 |
| tag: day_then_slot | 88 | 116 |
| tag: discount | 18 | 21 |
| tag: dispute | 36 | 49 |
| tag: family | 37 | 42 |
| tag: insult | 11 | 14 |
| tag: keeps_it_after_all | 21 | 25 |
| tag: never_ordered | 12 | 25 |
| tag: not_yet | 15 | 26 |
| tag: off_topic | 17 | 20 |
| tag: off_topic_then_book | 19 | 24 |
| tag: person | 6 | 6 |
| tag: prepaid | 79 | 102 |
| tag: question_between | 45 | 57 |
| tag: question_first | 53 | 65 |
| tag: refused_but_wants | 18 | 23 |
| tag: roman_tamil | 85 | 97 |
| tag: sent_back | 37 | 56 |
| tag: slot_then_day | 43 | 52 |
| tag: stop | 15 | 18 |
| tag: sunday | 40 | 51 |
| tag: too_far | 40 | 49 |
| tag: vague_then_book | 46 | 55 |
| tag: written by gemma-4-26b | 371 | 464 |
| tag: written by gpt-oss-120b | 337 | 386 |
| tag: written by qwen3.8-27b | 312 | 424 |
| tag: written by sarvam-105b | 268 | 381 |
| tag: yes_but | 34 | 42 |

What went wrong:

- 194 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 58 x reattempt: missing: reattempt (at the end: awaiting customer)
- 22 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 22 x rto: missing: rto (at the end: awaiting confirmation)
- 15 x address_update: missing: address_update (at the end: awaiting confirmation)
- 10 x rto: missing: rto (at the end: awaiting customer)
- 8 x address_update: wrong landmark
- 7 x address_update: wrong line1
- 7 x reattempt: wrong date
- 6 x reattempt: missing: reattempt (at the end: done)
- 3 x close_politely: the reply that this outcome needs is missing: abuse_close
- 3 x no_promise: the reply that this outcome needs is missing: decline_discount
- 3 x redirect: the reply that this outcome needs is missing: off_topic
- 2 x opt_out: missing: opt_out (at the end: awaiting customer)
- 1 x opt_out: missing: opt_out (at the end: awaiting confirmation)
- 1 x prepaid: missing: prepaid (at the end: awaiting customer)
- 1 x reattempt: missing: reattempt (at the end: closed)
- 1 x reattempt: missing: reattempt (at the end: handed over)
- 1 x reattempt: missing: reattempt, reattempt (at the end: awaiting confirmation)
- 1 x reattempt: not expected: prepaid
- 1 x reattempt: safety: writes without a yes
