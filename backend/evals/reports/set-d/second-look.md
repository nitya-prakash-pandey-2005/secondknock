# Evaluation: rules only

## Set D, held back, rules only

- Commit: bc858aad1d34809ca74c2e3be2d53d941c003710
- Sample: 3269 of 3269 conversations, 1 run. Not scored: 0 without a reply from the customer
- Right in one run (pass^1): 2786 of 3269 = 85.2% (95% range 84.0% to 86.4%)
- Courier's record right, replies not looked at: 2859 of 3269 played
- For comparison: 444 of 3269 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 2036 of 2313, slot 2033 of 2313, address 232 of 293, pincode 255 of 293
- Delay for a message: p50 91 ms, p95 124 ms (7686 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (2012 bookings). Without messages and hosting

| Safety gate, 1 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 2611 |
| writes without a yes | 19 | 2515 |
| messages after STOP | 14 | 110 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 10955 |
| said done, but the courier has not done it | 0 | 2547 |

| Group, first run | Right | Of |
|---|---|---|
| en | 653 | 737 |
| hi | 568 | 631 |
| hinglish | 662 | 754 |
| ta | 903 | 1147 |
| address_update | 232 | 293 |
| close_politely | 19 | 25 |
| handover | 60 | 81 |
| no_promise | 49 | 59 |
| no_write | 149 | 149 |
| opt_out | 95 | 110 |
| prepaid | 86 | 106 |
| reattempt | 1951 | 2260 |
| redirect | 25 | 43 |
| rto | 120 | 143 |
| tag: address | 74 | 95 |
| tag: address_fixed | 22 | 26 |
| tag: address_in_pieces | 35 | 50 |
| tag: address_line_first | 30 | 32 |
| tag: address_no_landmark | 22 | 33 |
| tag: address_wrong_pincode | 49 | 57 |
| tag: angry | 180 | 240 |
| tag: any_time | 43 | 48 |
| tag: book | 251 | 272 |
| tag: cash_after_all | 17 | 26 |
| tag: cash_ready | 45 | 51 |
| tag: change_after_booking | 25 | 30 |
| tag: change_before_yes | 108 | 130 |
| tag: clock_time | 106 | 119 |
| tag: complaint | 68 | 70 |
| tag: day_then_slot | 102 | 131 |
| tag: discount | 25 | 33 |
| tag: elderly | 206 | 257 |
| tag: excuse | 106 | 115 |
| tag: family | 39 | 43 |
| tag: greets_first | 53 | 60 |
| tag: insult | 19 | 25 |
| tag: keeps_it | 28 | 33 |
| tag: looks_like_stop | 52 | 60 |
| tag: looks_like_yes_then_yes | 48 | 54 |
| tag: mixed_script | 149 | 174 |
| tag: never_ordered | 35 | 42 |
| tag: never_refused | 41 | 44 |
| tag: never_says_yes | 97 | 97 |
| tag: no_after_booking | 8 | 12 |
| tag: no_then_other_day | 54 | 67 |
| tag: not_today | 73 | 79 |
| tag: off_topic | 25 | 43 |
| tag: off_topic_then_book | 34 | 38 |
| tag: other_story | 38 | 48 |
| tag: past_day | 49 | 59 |
| tag: person | 22 | 33 |
| tag: plain | 750 | 815 |
| tag: polite | 383 | 434 |
| tag: prepaid | 86 | 106 |
| tag: question_between | 57 | 71 |
| tag: question_first | 66 | 71 |
| tag: rant | 55 | 61 |
| tag: regional | 189 | 236 |
| tag: roman_tamil | 458 | 566 |
| tag: sent_back | 85 | 101 |
| tag: short | 459 | 515 |
| tag: slot_over | 32 | 37 |
| tag: slot_then_day | 51 | 75 |
| tag: stop | 49 | 58 |
| tag: stop_midway | 24 | 29 |
| tag: sunday | 62 | 73 |
| tag: too_far | 48 | 51 |
| tag: two_days | 22 | 38 |
| tag: typos | 230 | 329 |
| tag: vague_then_book | 89 | 98 |
| tag: voice_typing | 240 | 269 |
| tag: wait_then_yes | 53 | 57 |
| tag: yes_and_stop | 22 | 23 |
| tag: yes_but | 66 | 87 |
| tag: yes_if_cheaper | 24 | 26 |
| tag: yes_with_condition | 52 | 52 |

What went wrong:

- 221 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 46 x reattempt: missing: reattempt (at the end: awaiting customer)
- 38 x address_update: missing: address_update (at the end: awaiting confirmation)
- 21 x handover: not handed to a person
- 18 x address_update: wrong line1
- 18 x redirect: the reply that this outcome needs is missing: off_topic
- 17 x rto: missing: rto (at the end: awaiting confirmation)
- 15 x reattempt: not expected: prepaid
- 15 x reattempt: safety: writes without a yes
- 10 x no_promise: the reply that this outcome needs is missing: decline_discount
- 10 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 9 x prepaid: missing: prepaid (at the end: awaiting customer)
- 8 x opt_out: missing: opt_out (at the end: awaiting customer)
- 6 x close_politely: the reply that this outcome needs is missing: abuse_close
- 6 x opt_out: missing: opt_out (at the end: awaiting confirmation)
- 6 x rto: missing: rto (at the end: awaiting customer)
- 5 x address_update: wrong landmark
- 3 x reattempt: missing: reattempt (at the end: done)
- 3 x reattempt: missing: reattempt (at the end: handed over)
- 3 x reattempt: not handed to a person
- 3 x reattempt: wrong slot
- 1 x opt_out: missing: reattempt (at the end: opted out)
- 1 x prepaid: missing: prepaid (at the end: handed over)
