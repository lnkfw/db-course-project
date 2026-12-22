-- Аналитический отчёт №1: Ежемесячная сводка по категориям
WITH ad_month AS (
    SELECT date_trunc('month', created_at)::date month_start,
           category_id, COUNT(*) ads_created
    FROM ads GROUP BY 1,2
),
deal_month AS (
    SELECT date_trunc('month', d.created_at)::date month_start,
           a.category_id,
           COUNT(*) deals_created,
           COUNT(*) FILTER (WHERE d.status='completed') deals_completed,
           COUNT(*) FILTER (WHERE d.status='cancelled') deals_cancelled,
           SUM(d.deal_price) FILTER (WHERE d.status='completed') revenue,
           AVG(EXTRACT(EPOCH FROM (d.completed_at-d.created_at))/3600)
             FILTER (WHERE d.completed_at IS NOT NULL) avg_hours
    FROM deals d JOIN ads a ON a.ad_id=d.ad_id
    GROUP BY 1,2
)
SELECT COALESCE(am.month_start,dm.month_start) month_start,
       c.name category,
       COALESCE(am.ads_created,0) ads_created,
       COALESCE(dm.deals_created,0) deals_created,
       COALESCE(dm.deals_completed,0) deals_completed,
       COALESCE(dm.deals_cancelled,0) deals_cancelled,
       ROUND(COALESCE(dm.revenue,0),2) completed_revenue,
       ROUND(dm.avg_hours::numeric,2) average_completion_hours
FROM ad_month am
FULL JOIN deal_month dm
  ON dm.month_start=am.month_start AND dm.category_id=am.category_id
JOIN categories c ON c.category_id=COALESCE(am.category_id,dm.category_id)
ORDER BY month_start,c.name;


-- Аналитический отчёт №2: Эффективность продавцов
WITH seller_ads AS (
    SELECT seller_id,COUNT(*) total_ads,
           COUNT(*) FILTER (WHERE status='active') active_ads
    FROM ads GROUP BY seller_id
),
seller_chats AS (
    SELECT a.seller_id,COUNT(DISTINCT ch.chat_id) chats
    FROM ads a LEFT JOIN chats ch ON ch.ad_id=a.ad_id
    GROUP BY a.seller_id
),
seller_deals AS (
    SELECT a.seller_id,COUNT(d.deal_id) deals,
           COUNT(d.deal_id) FILTER (WHERE d.status='completed') completed,
           COUNT(d.deal_id) FILTER (WHERE d.status='cancelled') cancelled,
           SUM(d.deal_price) FILTER (WHERE d.status='completed') revenue
    FROM ads a LEFT JOIN deals d ON d.ad_id=a.ad_id
    GROUP BY a.seller_id
),
seller_reviews AS (
    SELECT a.seller_id,AVG(r.rating)::numeric avg_rating,COUNT(DISTINCT r.review_id) reviews
    FROM ads a LEFT JOIN deals d ON d.ad_id=a.ad_id
    LEFT JOIN reviews r ON r.deal_id = d.deal_id
    AND r.author_id = d.buyer_id
    GROUP BY a.seller_id
)
SELECT u.user_id,COALESCE(p.display_name,u.email) seller,
       sa.total_ads,sa.active_ads,sc.chats,sd.deals,sd.completed,sd.cancelled,
       ROUND(COALESCE(sd.revenue,0),2) completed_revenue,
       ROUND(100.0*sd.completed/NULLIF(sd.deals,0),2) completion_pct,
       ROUND(sr.avg_rating,2) avg_rating,sr.reviews,
       DENSE_RANK() OVER (ORDER BY sd.completed DESC,sd.revenue DESC NULLS LAST) seller_rank
FROM users u
JOIN seller_ads sa ON sa.seller_id=u.user_id
JOIN seller_chats sc ON sc.seller_id=u.user_id
JOIN seller_deals sd ON sd.seller_id=u.user_id
LEFT JOIN seller_reviews sr ON sr.seller_id=u.user_id
LEFT JOIN user_profiles p ON p.user_id=u.user_id
ORDER BY seller_rank,seller;
