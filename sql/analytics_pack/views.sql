CREATE OR REPLACE VIEW v_active_ads_by_category AS
SELECT
    c.category_id,
    c.name AS category_name,
    COUNT(a.ad_id) AS active_ads_count,
    ROUND(AVG(a.price), 2) AS average_asking_price,
    MIN(a.price) AS min_price,
    MAX(a.price) AS max_price
FROM categories c
LEFT JOIN ads a
    ON a.category_id = c.category_id
   AND a.status = 'active'
GROUP BY c.category_id, c.name;


CREATE OR REPLACE VIEW v_seller_reputation AS
SELECT
    u.user_id AS seller_id,
    COALESCE(p.display_name, u.email) AS seller_name,
    COUNT(DISTINCT a.ad_id) AS total_ads,
    COUNT(DISTINCT d.deal_id)
        FILTER (WHERE d.status = 'completed') AS completed_deals,
    ROUND(AVG(r.rating)::numeric, 2) AS average_rating,
    COUNT(DISTINCT r.review_id) AS reviews_count
FROM users u
LEFT JOIN user_profiles p
    ON p.user_id = u.user_id
LEFT JOIN ads a
    ON a.seller_id = u.user_id
LEFT JOIN deals d
    ON d.ad_id = a.ad_id
LEFT JOIN reviews r
    ON r.deal_id = d.deal_id
   AND r.author_id = d.buyer_id
GROUP BY u.user_id, p.display_name, u.email;


DROP MATERIALIZED VIEW IF EXISTS mv_monthly_deal_stats;

CREATE MATERIALIZED VIEW mv_monthly_deal_stats AS
SELECT
    date_trunc('month', d.created_at)::date AS month_start,
    c.category_id,
    c.name AS category_name,
    COUNT(*) AS deals_created,
    COUNT(*) FILTER (WHERE d.status = 'completed') AS deals_completed,
    COUNT(*) FILTER (WHERE d.status = 'cancelled') AS deals_cancelled,
    ROUND(AVG(d.deal_price), 2) AS average_deal_price,
    ROUND(
        (
            AVG(
                EXTRACT(EPOCH FROM (d.completed_at - d.created_at)) / 3600
            ) FILTER (WHERE d.completed_at IS NOT NULL)
        )::numeric,
        2
    ) AS avg_completion_hours
FROM deals d
JOIN ads a
    ON a.ad_id = d.ad_id
JOIN categories c
    ON c.category_id = a.category_id
GROUP BY
    date_trunc('month', d.created_at)::date,
    c.category_id,
    c.name
WITH NO DATA;

CREATE UNIQUE INDEX ux_mv_monthly_deal_stats
    ON mv_monthly_deal_stats (month_start, category_id);

REFRESH MATERIALIZED VIEW mv_monthly_deal_stats;
