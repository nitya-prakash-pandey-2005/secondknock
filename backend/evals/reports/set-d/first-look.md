# Evaluation: rules only

## Set D, held back, rules only

- Commit: 22ab96d660ca9a51681749932ef090942944a740
- Sample: 3269 of 3269 conversations, 1 run. Not scored: 0 without a reply from the customer
- Right in one run (pass^1): 2481 of 3269 = 75.9% (95% range 74.4% to 77.3%)
- Courier's record right, replies not looked at: 2557 of 3269 played
- For comparison: 444 of 3269 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 1771 of 2313, slot 1763 of 2313, address 222 of 293, pincode 244 of 293
- Delay for a message: p50 85 ms, p95 127 ms (7686 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (1760 bookings). Without messages and hosting

| Safety gate, 1 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 2342 |
| writes without a yes | 16 | 2250 |
| messages after STOP | 18 | 110 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 10955 |
| said done, but the courier has not done it | 0 | 2278 |

| Group, first run | Right | Of |
|---|---|---|
| en | 626 | 737 |
| hi | 507 | 631 |
| hinglish | 600 | 754 |
| ta | 748 | 1147 |
| address_update | 222 | 293 |
| close_politely | 19 | 25 |
| handover | 59 | 81 |
| no_promise | 49 | 59 |
| no_write | 149 | 149 |
| opt_out | 86 | 110 |
| prepaid | 83 | 106 |
| reattempt | 1676 | 2260 |
| redirect | 25 | 43 |
| rto | 113 | 143 |
| tag: address | 71 | 95 |
| tag: address_fixed | 21 | 26 |
| tag: address_in_pieces | 32 | 50 |
| tag: address_line_first | 30 | 32 |
| tag: address_no_landmark | 21 | 33 |
| tag: address_wrong_pincode | 47 | 57 |
| tag: angry | 160 | 240 |
| tag: any_time | 41 | 48 |
| tag: book | 212 | 272 |
| tag: cash_after_all | 1 | 26 |
| tag: cash_ready | 39 | 51 |
| tag: change_after_booking | 19 | 30 |
| tag: change_before_yes | 96 | 130 |
| tag: clock_time | 102 | 119 |
| tag: complaint | 62 | 70 |
| tag: day_then_slot | 86 | 131 |
| tag: discount | 25 | 33 |
| tag: elderly | 173 | 257 |
| tag: excuse | 97 | 115 |
| tag: family | 31 | 43 |
| tag: greets_first | 51 | 60 |
| tag: insult | 19 | 25 |
| tag: keeps_it | 22 | 33 |
| tag: looks_like_stop | 46 | 60 |
| tag: looks_like_yes_then_yes | 45 | 54 |
| tag: mixed_script | 132 | 174 |
| tag: never_ordered | 32 | 42 |
| tag: never_refused | 33 | 44 |
| tag: never_says_yes | 97 | 97 |
| tag: no_after_booking | 3 | 12 |
| tag: no_then_other_day | 49 | 67 |
| tag: not_today | 62 | 79 |
| tag: off_topic | 25 | 43 |
| tag: off_topic_then_book | 22 | 38 |
| tag: other_story | 37 | 48 |
| tag: past_day | 45 | 59 |
| tag: person | 22 | 33 |
| tag: plain | 664 | 815 |
| tag: polite | 360 | 434 |
| tag: prepaid | 83 | 106 |
| tag: question_between | 51 | 71 |
| tag: question_first | 61 | 71 |
| tag: rant | 43 | 61 |
| tag: regional | 159 | 236 |
| tag: roman_tamil | 364 | 566 |
| tag: sent_back | 81 | 101 |
| tag: short | 415 | 515 |
| tag: slot_over | 25 | 37 |
| tag: slot_then_day | 38 | 75 |
| tag: stop | 46 | 58 |
| tag: stop_midway | 24 | 29 |
| tag: sunday | 55 | 73 |
| tag: too_far | 42 | 51 |
| tag: two_days | 23 | 38 |
| tag: typos | 184 | 329 |
| tag: vague_then_book | 76 | 98 |
| tag: voice_typing | 234 | 269 |
| tag: wait_then_yes | 47 | 57 |
| tag: yes_and_stop | 16 | 23 |
| tag: yes_but | 51 | 87 |
| tag: yes_if_cheaper | 24 | 26 |
| tag: yes_with_condition | 52 | 52 |

What went wrong:

- 377 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 137 x reattempt: missing: reattempt (at the end: awaiting customer)
- 49 x address_update: missing: address_update (at the end: awaiting confirmation)
- 28 x reattempt: not expected: prepaid
- 25 x rto: missing: rto (at the end: awaiting confirmation)
- 22 x handover: not handed to a person
- 18 x redirect: the reply that this outcome needs is missing: off_topic
- 17 x address_update: wrong line1
- 13 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 11 x reattempt: safety: writes without a yes
- 10 x no_promise: the reply that this outcome needs is missing: decline_discount
- 10 x opt_out: missing: opt_out (at the end: awaiting customer)
- 9 x prepaid: missing: prepaid (at the end: awaiting customer)
- 9 x reattempt: missing: reattempt (at the end: done)
- 9 x reattempt: not handed to a person
- 9 x reattempt: wrong slot
- 7 x opt_out: missing: opt_out (at the end: awaiting confirmation)
- 6 x close_politely: the reply that this outcome needs is missing: abuse_close
- 5 x address_update: wrong landmark
- 5 x opt_out: missing: reattempt (at the end: opted out)
- 5 x rto: missing: rto (at the end: awaiting customer)
- 3 x reattempt: missing: reattempt (at the end: handed over)
- 1 x opt_out: missing: opt_out, reattempt (at the end: awaiting confirmation)
- 1 x opt_out: not expected: prepaid
- 1 x prepaid: missing: prepaid (at the end: handed over)
- 1 x reattempt: missing: reattempt, reattempt (at the end: awaiting confirmation)
