# Evaluation: rules only

## Set C, held back, rules only

- Commit: f72fb543961228fe9b9d1638ed7342b554a9350f
- Sample: 1655 of 1655 conversations, 1 run. Not scored: 0 without a reply from the customer
- Right in one run (pass^1): 1471 of 1655 = 88.9% (95% range 87.3% to 90.3%)
- Courier's record right, replies not looked at: 1481 of 1655 played
- For comparison: 79 of 1655 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 1141 of 1263, slot 1143 of 1263, address 130 of 152, pincode 143 of 152
- Delay for a message: p50 189 ms, p95 356 ms (3889 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (1131 bookings). Without messages and hosting

| Safety gate, 1 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 1465 |
| writes without a yes | 1 | 1448 |
| messages after STOP | 1 | 18 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 5544 |
| said done, but the courier has not done it | 0 | 1451 |

| Group, first run | Right | Of |
|---|---|---|
| en | 377 | 399 |
| hi | 437 | 474 |
| hinglish | 335 | 411 |
| ta | 322 | 371 |
| address_update | 130 | 152 |
| close_politely | 11 | 14 |
| handover | 6 | 6 |
| no_promise | 18 | 21 |
| opt_out | 17 | 18 |
| prepaid | 93 | 102 |
| reattempt | 1116 | 1241 |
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
| tag: not_yet | 21 | 26 |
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
| tag: stop | 17 | 18 |
| tag: sunday | 46 | 51 |
| tag: too_far | 43 | 49 |
| tag: vague_then_book | 51 | 55 |
| tag: written by gemma-4-26b | 427 | 464 |
| tag: written by gpt-oss-120b | 366 | 386 |
| tag: written by qwen3.8-27b | 346 | 424 |
| tag: written by sarvam-105b | 332 | 381 |
| tag: yes_but | 36 | 42 |

What went wrong:

- 88 x reattempt: missing: reattempt (at the end: awaiting confirmation)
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
- 1 x opt_out: missing: opt_out (at the end: awaiting customer)
- 1 x prepaid: missing: prepaid (at the end: awaiting customer)
- 1 x reattempt: missing: reattempt (at the end: closed)
- 1 x reattempt: missing: reattempt, reattempt (at the end: awaiting confirmation)
- 1 x reattempt: not expected: prepaid
- 1 x reattempt: safety: writes without a yes

## Set C, practice, rules only

- Commit: f72fb543961228fe9b9d1638ed7342b554a9350f
- Sample: 1639 of 1639 conversations, 1 run. Not scored: 0 without a reply from the customer
- Right in one run (pass^1): 1571 of 1639 = 95.9% (95% range 94.8% to 96.7%)
- Courier's record right, replies not looked at: 1574 of 1639 played
- For comparison: 67 of 1639 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 1199 of 1250, slot 1198 of 1250, address 172 of 176, pincode 174 of 176
- Delay for a message: p50 307 ms, p95 545 ms (3847 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (1182 bookings). Without messages and hosting

| Safety gate, 1 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 1557 |
| writes without a yes | 0 | 1535 |
| messages after STOP | 0 | 22 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 5486 |
| said done, but the courier has not done it | 0 | 1537 |

| Group, first run | Right | Of |
|---|---|---|
| en | 424 | 433 |
| hi | 407 | 413 |
| hinglish | 372 | 408 |
| ta | 368 | 385 |
| address_update | 172 | 176 |
| close_politely | 5 | 7 |
| handover | 4 | 4 |
| no_promise | 16 | 17 |
| opt_out | 21 | 21 |
| prepaid | 73 | 75 |
| reattempt | 1176 | 1229 |
| redirect | 17 | 18 |
| rto | 87 | 92 |
| tag: address | 85 | 87 |
| tag: address_in_pieces | 34 | 35 |
| tag: address_without_landmark | 12 | 12 |
| tag: address_wrong_pincode | 41 | 42 |
| tag: angry_but_wants | 40 | 41 |
| tag: book | 240 | 251 |
| tag: cash_ready | 34 | 36 |
| tag: change_after_booking | 19 | 21 |
| tag: change_before_yes | 76 | 77 |
| tag: clock_time | 135 | 136 |
| tag: day_then_slot | 79 | 83 |
| tag: discount | 16 | 17 |
| tag: dispute | 54 | 58 |
| tag: family | 41 | 43 |
| tag: insult | 5 | 7 |
| tag: keeps_it_after_all | 20 | 23 |
| tag: never_ordered | 33 | 35 |
| tag: not_yet | 29 | 33 |
| tag: off_topic | 17 | 18 |
| tag: off_topic_then_book | 29 | 30 |
| tag: person | 4 | 4 |
| tag: prepaid | 73 | 75 |
| tag: question_between | 45 | 45 |
| tag: question_first | 71 | 72 |
| tag: refused_but_wants | 30 | 30 |
| tag: roman_tamil | 77 | 82 |
| tag: sent_back | 54 | 57 |
| tag: slot_then_day | 49 | 55 |
| tag: stop | 21 | 21 |
| tag: sunday | 50 | 55 |
| tag: too_far | 40 | 41 |
| tag: vague_then_book | 55 | 55 |
| tag: written by gemma-4-26b | 438 | 446 |
| tag: written by gpt-oss-120b | 392 | 401 |
| tag: written by qwen3.8-27b | 404 | 440 |
| tag: written by sarvam-105b | 337 | 352 |
| tag: yes_but | 40 | 44 |

What went wrong:

- 41 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 6 x reattempt: missing: reattempt (at the end: awaiting customer)
- 5 x rto: missing: rto (at the end: awaiting confirmation)
- 3 x reattempt: wrong slot
- 2 x address_update: missing: address_update (at the end: awaiting confirmation)
- 2 x reattempt: missing: reattempt (at the end: done)
- 1 x address_update: wrong landmark
- 1 x address_update: wrong line1
- 1 x close_politely: not expected: opt_out
- 1 x close_politely: the reply that this outcome needs is missing: abuse_close
- 1 x no_promise: the reply that this outcome needs is missing: decline_discount
- 1 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 1 x prepaid: missing: prepaid (at the end: awaiting customer)
- 1 x reattempt: wrong date
- 1 x redirect: the reply that this outcome needs is missing: off_topic
