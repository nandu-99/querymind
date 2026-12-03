SELECT COUNT(DISTINCT failed.order_id) AS recovered_order_count
FROM marketplace.payments AS failed
WHERE failed.status = 'failed'
  AND EXISTS (
      SELECT 1
      FROM marketplace.payments AS captured
      WHERE captured.order_id = failed.order_id
        AND captured.status = 'captured'
        AND captured.captured_at > failed.attempted_at
  );
