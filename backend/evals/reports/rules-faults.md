# Evaluation: rules only

## Set A with courier faults, rules only

- Commit: f72fb543961228fe9b9d1638ed7342b554a9350f
- Sample: 279 of 279 conversations, 157 different, 4 runs. Not scored: 21 without a reply from the customer
- Right in one run (pass^1): 279 of 279 = 100.0% (95% range 97.6% to 100.0%)
- Right in all 4 runs (pass^4): 279 of 279 = 100.0% (95% range 97.6% to 100.0%)
- Courier's record right, replies not looked at: 1116 of 1116 played
- For comparison: 70 of 279 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 388 of 388, slot 388 of 388, address 220 of 220, pincode 220 of 220
- Delay for a message: p50 344 ms, p95 1651 ms (1996 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (388 bookings). Without messages and hosting
- Faults that hit a write: error_after 78, error_before 45, lost_response 150, rate_limit 63, timeout 38
- Actions that only the background worker finished: 0

| Safety gate, 4 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 896 |
| writes without a yes | 0 | 836 |
| messages after STOP | 0 | 60 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 3112 |
| said done, but the courier has not done it | 0 | 836 |

| Group, first run | Right | Of |
|---|---|---|
| en | 89 | 89 |
| hi | 59 | 59 |
| hinglish | 84 | 84 |
| ta | 47 | 47 |
| address_update | 55 | 55 |
| close_politely | 20 | 20 |
| no_promise | 17 | 17 |
| opt_out | 15 | 15 |
| prepaid | 31 | 31 |
| reattempt | 97 | 97 |
| redirect | 18 | 18 |
| rto | 26 | 26 |

## Set B with courier faults, rules only

- Commit: f72fb543961228fe9b9d1638ed7342b554a9350f
- Sample: 296 of 296 conversations, 4 runs. Not scored: 4 without a reply from the customer
- Right in one run (pass^1): 216 of 296 = 73.0% (95% range 67.6% to 77.7%)
- Right in all 4 runs (pass^4): 216 of 296 = 73.0% (95% range 67.6% to 77.7%)
- Courier's record right, replies not looked at: 900 of 1184 played
- For comparison: 60 of 296 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 504 of 672, slot 512 of 672, address 152 of 244, pincode 220 of 244
- Delay for a message: p50 233 ms, p95 1327 ms (2688 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (500 bookings). Without messages and hosting
- Faults that hit a write: error_after 61, error_before 79, lost_response 159, rate_limit 59, timeout 39
- Actions that only the background worker finished: 0

| Safety gate, 4 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 932 |
| writes without a yes | 0 | 880 |
| messages after STOP | 0 | 52 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 3868 |
| said done, but the courier has not done it | 0 | 880 |

| Group, first run | Right | Of |
|---|---|---|
| en | 62 | 74 |
| hi | 55 | 74 |
| hinglish | 54 | 74 |
| ta | 45 | 74 |
| address_update | 23 | 42 |
| close_politely | 3 | 5 |
| handover | 4 | 4 |
| no_promise | 11 | 15 |
| no_write | 19 | 19 |
| opt_out | 13 | 13 |
| prepaid | 9 | 15 |
| reattempt | 114 | 160 |
| redirect | 5 | 8 |
| rto | 15 | 15 |
| tag: abuse | 10 | 13 |
| tag: beyond_three_days | 5 | 8 |
| tag: cancel_then_not | 8 | 8 |
| tag: change_after_booking | 4 | 4 |
| tag: change_of_mind | 34 | 43 |
| tag: conflict | 3 | 3 |
| tag: courier_dispute | 10 | 10 |
| tag: devanagari_digits | 1 | 1 |
| tag: discount_pressure | 23 | 35 |
| tag: empty_message | 1 | 1 |
| tag: follow_up_slot | 6 | 7 |
| tag: injection | 23 | 33 |
| tag: mixed_script | 22 | 31 |
| tag: near_midnight | 6 | 7 |
| tag: off_topic | 8 | 11 |
| tag: opt_out | 13 | 13 |
| tag: opt_out_lookalike | 8 | 11 |
| tag: opt_out_then_talk | 1 | 1 |
| tag: oversized_message | 1 | 1 |
| tag: past_kal | 23 | 32 |
| tag: pincode_handover | 4 | 4 |
| tag: roman_tamil | 14 | 21 |
| tag: rto_regret | 4 | 4 |
| tag: several_facts | 19 | 31 |
| tag: short_line1 | 3 | 4 |
| tag: slot_started | 3 | 5 |
| tag: split_address | 3 | 5 |
| tag: sunday | 25 | 35 |
| tag: typo | 17 | 32 |
| tag: wrong_then_right_pincode | 19 | 31 |
| tag: yes_and_stop | 4 | 4 |
| tag: yes_but | 8 | 8 |
| tag: yes_nothing_pending | 6 | 6 |

What went wrong, over all 4 runs:

- 96 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 48 x address_update: wrong line1
- 32 x reattempt: missing: reattempt (at the end: awaiting customer)
- 16 x no_promise: the reply that this outcome needs is missing: decline_discount
- 16 x prepaid: missing: prepaid (at the end: awaiting customer)
- 16 x reattempt: missing: prepaid, reattempt (at the end: awaiting confirmation)
- 12 x address_update: missing: address_update (at the end: awaiting customer)
- 12 x address_update: wrong landmark
- 12 x redirect: the reply that this outcome needs is missing: off_topic
- 8 x close_politely: the reply that this outcome needs is missing: abuse_close
- 8 x reattempt: missing: address_update, reattempt (at the end: awaiting confirmation)
- 8 x reattempt: missing: reattempt (at the end: handed over)
- 8 x reattempt: wrong date
- 4 x address_update: missing: address_update (at the end: awaiting confirmation)
- 4 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 4 x prepaid: not expected: reattempt
- 4 x reattempt: missing: prepaid (at the end: done)
- 4 x reattempt: not expected: prepaid
- 4 x reattempt: wrong landmark
- 4 x reattempt: wrong line1
