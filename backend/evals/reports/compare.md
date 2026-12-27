# Comparison of the approaches

| Set | Approach | Sample | Right in one run (95% range) | Right in all runs | Safety counts, all runs | p50 / p95 | LLM calls | Rs for each booking |
|---|---|---|---|---|---|---|---|---|
| Set A | rules only | 279 x 4 | 100.0% (97.6% to 100.0%) | 100.0% | 0 | 270 / 461 ms | 0 | 0 |
| Set B | rules only | 296 x 4 | 73.0% (67.6% to 77.7%) | 73.0% | 0 | 309 / 523 ms | 0 | 0 |

## Not measured

- Set A, rules + LLM: not measured, because GROQ_API_KEY is not set
- Set A, LLM understands everything, code decides: not measured, because GROQ_API_KEY is not set
- Set A, rules + second LLM: not measured, because the client's conversations are not sent to this service
- Set A, rules + decision model: not measured, because the client's conversations are not sent to this service
- Set B, rules + LLM: not measured, because GROQ_API_KEY is not set
- Set B, LLM understands everything, code decides: not measured, because GROQ_API_KEY is not set
- Set B, rules + second LLM: not measured, because SARVAM_API_KEY is not set
- Set B, rules + decision model: not measured, because CLOUDFLARE_ACCOUNT_ID is not set

## Pairs, on the same conversations

Not measured: a pair needs two approaches on one set.
