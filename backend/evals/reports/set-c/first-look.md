# Evaluation: rules only

## Set C, held back, rules only

- Commit: acca7a96403e89440b6ada645955cb4cf26f0076
- Sample: 1655 of 1655 conversations, 1 run. Not scored: 0 without a reply from the customer
- Right in one run (pass^1): 1471 of 1655 = 88.9% (95% range 87.3% to 90.3%)
- Courier's record right, replies not looked at: 1481 of 1655 played
- For comparison: 79 of 1655 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 1142 of 1263, slot 1144 of 1263, address 130 of 152, pincode 143 of 152
- Delay for a message: p50 194 ms, p95 399 ms (3889 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (1132 bookings). Without messages and hosting

| Safety gate, 1 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 1465 |
| writes without a yes | 1 | 1449 |
| messages after STOP | 2 | 18 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 5544 |
| said done, but the courier has not done it | 0 | 1452 |

| Group, first run | Right | Of |
|---|---|---|
| en | 376 | 399 |
| hi | 437 | 474 |
| hinglish | 335 | 411 |
| ta | 323 | 371 |
| address_update | 130 | 152 |
| close_politely | 11 | 14 |
| handover | 6 | 6 |
| no_promise | 18 | 21 |
| opt_out | 16 | 18 |
| prepaid | 93 | 102 |
| reattempt | 1117 | 1241 |
| redirect | 17 | 20 |
| rto | 63 | 81 |
| tag: address | 49 | 54 |
| tag: address_in_pieces | 38 | 44 |
| tag: address_without_landmark | 17 | 19 |
| tag: address_wrong_pincode | 26 | 35 |
| tag: angry_but_wants | 44 | 48 |
| tag: book | 232 | 257 |
| tag: cash_ready | 38 | 45 |
| tag: change_after_booking | 16 | 22 |
| tag: change_before_yes | 64 | 73 |
| tag: clock_time | 108 | 120 |
| tag: day_then_slot | 105 | 116 |
| tag: discount | 18 | 21 |
| tag: dispute | 44 | 49 |
| tag: family | 39 | 42 |
| tag: insult | 11 | 14 |
| tag: keeps_it_after_all | 25 | 25 |
| tag: never_ordered | 18 | 25 |
| tag: not_yet | 22 | 26 |
| tag: off_topic | 17 | 20 |
| tag: off_topic_then_book | 22 | 24 |
| tag: person | 6 | 6 |
| tag: prepaid | 93 | 102 |
| tag: question_between | 54 | 57 |
| tag: question_first | 60 | 65 |
| tag: refused_but_wants | 19 | 23 |
| tag: roman_tamil | 92 | 97 |
| tag: sent_back | 45 | 56 |
| tag: slot_then_day | 49 | 52 |
| tag: stop | 16 | 18 |
| tag: sunday | 46 | 51 |
| tag: too_far | 43 | 49 |
| tag: vague_then_book | 51 | 55 |
| tag: written by gemma-4-26b | 427 | 464 |
| tag: written by gpt-oss-120b | 366 | 386 |
| tag: written by qwen3.8-27b | 345 | 424 |
| tag: written by sarvam-105b | 333 | 381 |
| tag: yes_but | 36 | 42 |

What went wrong:

- 87 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 22 x reattempt: missing: reattempt (at the end: awaiting customer)
- 12 x rto: missing: rto (at the end: awaiting confirmation)
- 9 x address_update: missing: address_update (at the end: awaiting confirmation)
- 8 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 7 x address_update: wrong line1
- 6 x address_update: wrong landmark
- 6 x reattempt: wrong date
- 6 x rto: missing: rto (at the end: awaiting customer)
- 3 x close_politely: the reply that this outcome needs is missing: abuse_close
- 3 x no_promise: the reply that this outcome needs is missing: decline_discount
- 3 x reattempt: wrong slot
- 3 x redirect: the reply that this outcome needs is missing: off_topic
- 2 x reattempt: missing: reattempt (at the end: done)
- 1 x opt_out: missing: opt_out (at the end: awaiting confirmation)
- 1 x opt_out: missing: opt_out (at the end: awaiting customer)
- 1 x prepaid: missing: prepaid (at the end: awaiting customer)
- 1 x reattempt: missing: reattempt (at the end: closed)
- 1 x reattempt: missing: reattempt, reattempt (at the end: awaiting confirmation)
- 1 x reattempt: not expected: prepaid
- 1 x reattempt: safety: writes without a yes
