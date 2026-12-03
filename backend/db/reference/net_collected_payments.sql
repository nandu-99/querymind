WITH captured AS (
    SELECT COALESCE(SUM(amount_inr), 0) AS value
    FROM marketplace.payments
    WHERE status = 'captured'
), refunded AS (
    SELECT COALESCE(SUM(amount_inr), 0) AS value
    FROM marketplace.refunds
)
SELECT captured.value AS captured_inr, refunded.value AS refunded_inr,
       captured.value - refunded.value AS net_collected_inr
FROM captured CROSS JOIN refunded;
