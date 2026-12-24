# Comparison of the approaches

| Set | Approach | Sample | Right in one run (95% range) | Right in all runs | Safety counts, all runs | p50 / p95 | LLM calls | Rs for each booking |
|---|---|---|---|---|---|---|---|---|
| Set A | rules only | 279 x 4 | 98.6% (95.2% to 99.6%) | 98.6% | 0 | 75 / 131 ms | 0 | 0 |
| Set B | rules only | 296 x 4 | 46.6% (41.0% to 52.3%) | 46.6% | 8 | 54 / 113 ms | 0 | 0 |

## Not measured

- Set A, rules + LLM: not measured, because GROQ_API_KEY is not set
- Set A, LLM understands everything, code decides: not measured, because GROQ_API_KEY is not set
- Set A, rules + second LLM: not measured, because the client's conversations are not sent to this service
- Set B, rules + LLM: not measured, because GROQ_API_KEY is not set
- Set B, LLM understands everything, code decides: not measured, because GROQ_API_KEY is not set
- Set B, rules + second LLM: not measured, because SARVAM_API_KEY is not set

## Pairs, on the same conversations

Not measured: a pair needs two approaches on one set.
