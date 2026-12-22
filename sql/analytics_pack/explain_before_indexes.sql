EXPLAIN (ANALYZE, BUFFERS)
SELECT ad_id, title, price, created_at
FROM ads
WHERE status = 'active'
  AND category_id = (
      SELECT category_id
      FROM categories
      WHERE LOWER(name) = LOWER('Электроника')
  )
ORDER BY created_at DESC
LIMIT 50;

EXPLAIN (ANALYZE, BUFFERS)
SELECT deal_id, status, created_at, deal_price
FROM deals
WHERE buyer_id = 25
ORDER BY created_at DESC
LIMIT 100;

EXPLAIN (ANALYZE, BUFFERS)
SELECT category_id, COUNT(*), AVG(price)
FROM ads
WHERE status = 'active'
GROUP BY category_id;
