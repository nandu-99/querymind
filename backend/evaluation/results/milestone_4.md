# Milestone 4 chat workflow benchmark

All 60 original questions and all 10 fresh questions completed on snapshots 1729 and 2718. The Milestone 3 comparison uses the same questions, reference rows, `openai/gpt-oss-20b` model, and low reasoning effort. The new run used chat's saved glossary lookup, metric clarification, and semantic SQL checks. The [runner instructions](../../../README.md#reproduce-the-current-chat-benchmark) reproduce the three suites.

| Metric | Original before | Original after | Fresh before | Fresh after |
| --- | ---: | ---: | ---: | ---: |
| Exact SQL results | 88/108 (81.5%) | 86/108 (79.6%) | 14/16 (87.5%) | 14/16 (87.5%) |
| Correct clarification decisions | 12/12 | 12/12 | 2/4 | 4/4 |
| Unnecessary clarifications | 0 | 0 | 0 | 0 |
| SQL ran and returned wrong rows | 16 | 16 | 2 | 0 |
| SQL validation or execution errors | 4 | 6 | 0 | 2 |
| Correct after repair | 4/6 | 6/10 | — | 2/2 |
| Turn latency p50 / p95 (ms) | 743 / 1,548 | 1,352 / 2,351 | 812 / 1,146 | 1,235 / 2,344 |
| Successful Groq requests | 63 | 125 | 10 | 19 |
| Prompt / completion tokens | 67,158 / 12,743 | 95,226 / 16,757 | 10,322 / 2,410 | 15,671 / 2,433 |
| Rate-limit waits | 49 | 99 | 6 | 12 |
| Terminal provider errors | 0 | 0 | 0 | 0 |

On the original suite, 12 SQL results moved from incorrect to correct and 14 moved in the other direction. This comparison measures the combined workflow changes in one run per version. It does not isolate the effect of the glossary from model variation or the other changes. Both snapshots reuse identical provider requests where possible. Latency covers the backend workflow with quota waits excluded. Token totals count successful provider responses once.

Glossary lookup accounted for 60 of the 125 original-suite requests and 18,769 prompt and 2,898 completion tokens. A definition was selected for 9 of the 60 questions on both snapshots. On the fresh suite, lookup accounted for 9 requests and 2,891 prompt and 481 completion tokens. A definition was selected for 5 of the 10 questions on both snapshots.

## On-time delivery retest

The direct question and the clarification reply both selected on-time delivery rate and matched the March 2026 reference results. The ambiguous question asked which metric to compare on both snapshots before generating SQL.

| Snapshot | Kochi | New Delhi |
| --- | ---: | ---: |
| 1729 | 73.10% | 78.22% |
| 2718 | 69.79% | 75.96% |

## Failure examples

- **Net collections.** The model selected the right metric, then required a refund date in a query with a left join. That excluded captures without a refund and returned ₹313,608.34 on snapshot 1729. Separately summing captures and refunds gave ₹21,925,024.67.
- **Result shape.** A question asking for one count of customers with deliveries to multiple states returned one row per qualifying customer. The reference returned a single count of 1,693 on snapshot 1729.
- **Calendar date extraction.** The fresh COD question generated `DATE(captured_at)`, a function form outside the allowlist. The reference uses `captured_at::date` and a half-open timestamp filter.
- **Split shipments.** The current workflow matched the reference on both snapshots, including 420 qualifying Ahmedabad orders on snapshot 1729.

[Milestone 3 comparison](milestone_3.md) · [Original suite checkpoint](milestone_4_benchmark.json) · [Fresh suite checkpoint](milestone_4_reliability.json) · [On-time retest checkpoint](milestone_4_on_time.json)
