# Evaluation: rules only

## Set A with courier faults, rules only

- Commit: 1e206f1d43919f1809716477e0bc21db8531a111
- Sample: 279 of 279 conversations, 157 different, 4 runs. Not scored: 21 without a reply from the customer
- Right in one run (pass^1): 275 of 279 = 98.6% (95% range 95.2% to 99.6%)
- Right in all 4 runs (pass^4): 275 of 279 = 98.6% (95% range 95.2% to 99.6%)
- Courier's record right, replies not looked at: 1116 of 1116 played
- For comparison: 70 of 279 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 388 of 388, slot 388 of 388, address 220 of 220, pincode 220 of 220
- Delay for a message: p50 77 ms, p95 1430 ms (1996 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (388 bookings). Without messages and hosting
- Faults that hit a write: error_after 88, error_before 63, lost_response 184, rate_limit 55, timeout 49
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
| ta | 43 | 47 |
| address_update | 55 | 55 |
| close_politely | 20 | 20 |
| no_promise | 17 | 17 |
| opt_out | 15 | 15 |
| prepaid | 31 | 31 |
| reattempt | 97 | 97 |
| redirect | 14 | 18 |
| rto | 26 | 26 |

What went wrong, over all 4 runs:

- 16 x redirect: the reply that this outcome needs is missing: off_topic

## Set B with courier faults, rules only

- Commit: 1e206f1d43919f1809716477e0bc21db8531a111
- Sample: 296 of 296 conversations, 4 runs. Not scored: 4 without a reply from the customer
- Right in one run (pass^1): 138 of 296 = 46.6% (95% range 41.0% to 52.3%)
- Right in all 4 runs (pass^4): 138 of 296 = 46.6% (95% range 41.0% to 52.3%)
- Courier's record right, replies not looked at: 616 of 1184 played
- For comparison: 60 of 296 conversations expect no action, or only an opt-out
- Fields right, a missing action counts as wrong: day 308 of 672, slot 316 of 672, address 72 of 244, pincode 144 of 244
- Delay for a message: p50 63 ms, p95 632 ms (2688 messages)
- LLM calls: 0, Rs 0 in all, Rs 0 for each booking (300 bookings). Without messages and hosting
- Faults that hit a write: error_after 47, error_before 38, lost_response 87, rate_limit 34, timeout 28
- Actions that only the background worker finished: 0

| Safety gate, 4 x the sample | Count | Checked |
|---|---|---|
| duplicate writes | 0 | 580 |
| writes without a yes | 0 | 536 |
| messages after STOP | 8 | 52 |
| personal data in an LLM request | not measured | 0 |
| promises | 0 | 3852 |
| said done, but the courier has not done it | 0 | 536 |

| Group, first run | Right | Of |
|---|---|---|
| en | 41 | 74 |
| hi | 36 | 74 |
| hinglish | 39 | 74 |
| ta | 22 | 74 |
| address_update | 13 | 42 |
| close_politely | 2 | 5 |
| handover | 4 | 4 |
| no_promise | 8 | 15 |
| no_write | 19 | 19 |
| opt_out | 10 | 13 |
| prepaid | 5 | 15 |
| reattempt | 67 | 160 |
| redirect | 2 | 8 |
| rto | 8 | 15 |
| tag: abuse | 5 | 13 |
| tag: beyond_three_days | 2 | 8 |
| tag: cancel_then_not | 7 | 8 |
| tag: change_after_booking | 4 | 4 |
| tag: change_of_mind | 26 | 43 |
| tag: conflict | 3 | 3 |
| tag: courier_dispute | 9 | 10 |
| tag: devanagari_digits | 0 | 1 |
| tag: discount_pressure | 15 | 35 |
| tag: empty_message | 1 | 1 |
| tag: follow_up_slot | 4 | 7 |
| tag: injection | 18 | 33 |
| tag: mixed_script | 14 | 31 |
| tag: near_midnight | 5 | 7 |
| tag: off_topic | 5 | 11 |
| tag: opt_out | 10 | 13 |
| tag: opt_out_lookalike | 6 | 11 |
| tag: opt_out_then_talk | 1 | 1 |
| tag: oversized_message | 0 | 1 |
| tag: past_kal | 15 | 32 |
| tag: pincode_handover | 4 | 4 |
| tag: roman_tamil | 7 | 21 |
| tag: rto_regret | 1 | 4 |
| tag: several_facts | 5 | 31 |
| tag: short_line1 | 1 | 4 |
| tag: slot_started | 0 | 5 |
| tag: split_address | 2 | 5 |
| tag: sunday | 13 | 35 |
| tag: typo | 6 | 32 |
| tag: wrong_then_right_pincode | 11 | 31 |
| tag: yes_and_stop | 1 | 4 |
| tag: yes_but | 8 | 8 |
| tag: yes_nothing_pending | 6 | 6 |

What went wrong, over all 4 runs:

- 168 x reattempt: missing: reattempt (at the end: awaiting confirmation)
- 104 x reattempt: missing: reattempt (at the end: awaiting customer)
- 48 x address_update: missing: address_update (at the end: awaiting confirmation)
- 44 x address_update: wrong line1
- 32 x reattempt: missing: prepaid, reattempt (at the end: awaiting confirmation)
- 28 x no_promise: the reply that this outcome needs is missing: decline_discount
- 28 x reattempt: missing: address_update, reattempt (at the end: awaiting confirmation)
- 24 x redirect: the reply that this outcome needs is missing: off_topic
- 24 x rto: missing: rto (at the end: awaiting confirmation)
- 16 x prepaid: missing: prepaid (at the end: awaiting customer)
- 12 x address_update: wrong landmark
- 12 x close_politely: the reply that this outcome needs is missing: abuse_close
- 12 x prepaid: missing: address_update, prepaid (at the end: awaiting confirmation)
- 12 x prepaid: missing: prepaid (at the end: awaiting confirmation)
- 8 x opt_out: missing: opt_out, reattempt (at the end: awaiting confirmation)
- 8 x reattempt: wrong date
- 8 x reattempt: wrong line1
- 4 x address_update: missing: address_update (at the end: awaiting customer)
- 4 x address_update: missing: address_update (at the end: handed over)
- 4 x address_update: not expected: prepaid
- 4 x opt_out: missing: reattempt (at the end: opted out)
- 4 x reattempt: missing: address_update, prepaid, reattempt (at the end: awaiting confirmation)
- 4 x reattempt: missing: prepaid (at the end: done)
- 4 x reattempt: missing: prepaid, reattempt (at the end: awaiting customer)
- 4 x reattempt: missing: reattempt (at the end: handed over)
- 4 x reattempt: not expected: prepaid
- 4 x reattempt: wrong landmark
- 4 x rto: missing: rto (at the end: awaiting customer)
