# Milestone 3 reliability report

Both live regression runs completed all **60 questions** on the same two PostgreSQL snapshots. The model was `openai/gpt-oss-20b` with low reasoning effort, and both runs used the same question manifest and reference answers. The updated run resumed from its checkpoint after a provider quota pause.

| Metric across both snapshots | Before | After |
| --- | ---: | ---: |
| Exact SQL results | 44/108 (40.7%) | 88/108 (81.5%) |
| Correct clarification decisions | 12/12 | 12/12 |
| Asked for clarification on an answerable question | 18 | 0 |
| SQL validation or execution errors | 36 | 4 |
| SQL ran and returned incorrect rows | 10 | 16 |
| Correct results after repair | 4/6 | 4/6 |
| Turn latency p50 / p95 (ms) | 699 / 1,223 | 743 / 1,548 |
| Prompt / completion tokens | 60,603 / 12,248 | 67,158 / 12,743 |

The net gain was **40.7 percentage points** using the unrounded scores. Fifty-two SQL results changed from incorrect to correct, and eight moved in the opposite direction. Latency excludes waits imposed by Groq. These are results from one model run per version. A proposal may be shared across both snapshots.

## Remaining errors

- **Aggregation level.** The split-shipment query applied `HAVING COUNT(DISTINCT shipment_id) > 1` to each city. On snapshot 1729 it returned 3,906 Ahmedabad orders instead of 420 from the reference query. The reference counts shipments per order before aggregating by city.
- **Currency precision.** The whole-order capture query for Grocery and Books qualified orders correctly but rounded the sum to whole rupees. It returned ₹8,730,279 against a reference of ₹8,730,278.93 on snapshot 1729.
- **Refund joins and dates.** Some queries used the order's payment methods in place of the methods of payments actually refunded, omitted the received-return filter, or applied an order status the user had not requested.
- **Rejected SQL.** PostgreSQL failed to parse one query even after repair. The other rejection was for `IFNULL`. The 36 earlier time-zone failures did not recur.

## Fresh reliability suite

Live scoring completed all ten fresh questions. The eight answerable questions produced 16 reference results, with different totals across the two snapshots.

| Fresh SQL cases | Exact results |
| --- | ---: |
| Date boundaries | 6/6 |
| City and category | 2/4 |
| Mixed-order payments | 6/6 |
| Total | 14/16 (87.5%) |

The Lucknow Beauty-unit query joined an order ID to an address's customer ID. It returned `NULL` on both snapshots, where the reference sums were 56 and 54 units. The Jaipur and New Delhi merchandise values matched to the paise.

QueryMind asked for the missing allocation rule on both snapshots. When asked which city performed better, it assumed that performance meant delivered order count. The clarification score was **2/4**.

[Earlier baseline checkpoint](milestone_2.json) · [Regression checkpoint](milestone_3_regression.json) · [Fresh checkpoint](milestone_3_fresh.json) · [Fresh questions](../reliability_cases.json) · [Fresh reference SQL](../reliability_reference.sql)
