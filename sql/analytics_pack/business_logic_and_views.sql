CREATE OR REPLACE FUNCTION set_ads_updated_at()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at:=NOW(); RETURN NEW; END; $$;
DROP TRIGGER IF EXISTS trg_ads_updated_at ON ads;
CREATE TRIGGER trg_ads_updated_at BEFORE UPDATE ON ads
FOR EACH ROW EXECUTE FUNCTION set_ads_updated_at();

CREATE OR REPLACE FUNCTION audit_market_changes()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_actor BIGINT; v_old JSONB; v_new JSONB; v_id BIGINT;
BEGIN
 v_actor:=NULLIF(current_setting('app.user_id',true),'')::BIGINT;
 IF TG_OP='INSERT' THEN
   v_new:=to_jsonb(NEW); v_id:=(v_new->>TG_ARGV[0])::BIGINT;
 ELSIF TG_OP='UPDATE' THEN
   v_old:=to_jsonb(OLD); v_new:=to_jsonb(NEW); v_id:=(v_new->>TG_ARGV[0])::BIGINT;
 ELSE
   v_old:=to_jsonb(OLD); v_id:=(v_old->>TG_ARGV[0])::BIGINT;
 END IF;
 INSERT INTO audit_log(entity_type,entity_id,operation_type,old_data,new_data,actor_user_id)
 VALUES(TG_TABLE_NAME,v_id,TG_OP,v_old,v_new,v_actor);
 IF TG_OP='DELETE' THEN RETURN OLD; END IF;
 RETURN NEW;
END; $$;
DROP TRIGGER IF EXISTS trg_audit_ads ON ads;
CREATE TRIGGER trg_audit_ads AFTER INSERT OR UPDATE OR DELETE ON ads
FOR EACH ROW EXECUTE FUNCTION audit_market_changes('ad_id');
DROP TRIGGER IF EXISTS trg_audit_deals ON deals;
CREATE TRIGGER trg_audit_deals AFTER INSERT OR UPDATE OR DELETE ON deals
FOR EACH ROW EXECUTE FUNCTION audit_market_changes('deal_id');

CREATE OR REPLACE FUNCTION confirm_deal(p_deal_id BIGINT,p_user_id BIGINT)
RETURNS TEXT LANGUAGE plpgsql AS $$
DECLARE v_deal deals%ROWTYPE; v_seller_id BIGINT;
BEGIN
 SELECT * INTO v_deal FROM deals WHERE deal_id=p_deal_id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Сделка % не найдена',p_deal_id USING ERRCODE='P0002'; END IF;
 IF v_deal.status<>'accepted' THEN
   RAISE EXCEPTION 'Подтверждать можно только принятую сделку' USING ERRCODE='check_violation';
 END IF;
 SELECT seller_id INTO v_seller_id FROM ads WHERE ad_id=v_deal.ad_id FOR UPDATE;
 IF p_user_id=v_deal.buyer_id THEN
   UPDATE deals SET buyer_confirmed_at=COALESCE(buyer_confirmed_at,NOW()) WHERE deal_id=p_deal_id;
 ELSIF p_user_id=v_seller_id THEN
   UPDATE deals SET seller_confirmed_at=COALESCE(seller_confirmed_at,NOW()) WHERE deal_id=p_deal_id;
 ELSE
   RAISE EXCEPTION 'Пользователь не является участником сделки' USING ERRCODE='insufficient_privilege';
 END IF;
 SELECT * INTO v_deal FROM deals WHERE deal_id=p_deal_id;
 IF v_deal.buyer_confirmed_at IS NOT NULL AND v_deal.seller_confirmed_at IS NOT NULL THEN
   UPDATE deals SET status='completed',completed_at=COALESCE(completed_at,NOW()) WHERE deal_id=p_deal_id;
   UPDATE ads SET status='sold' WHERE ad_id=v_deal.ad_id;
   RETURN 'completed';
 END IF;
 RETURN 'waiting_for_second_confirmation';
END; $$;

CREATE OR REPLACE FUNCTION validate_review_for_completed_deal()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_status VARCHAR(20); v_buyer BIGINT; v_seller BIGINT;
BEGIN
 SELECT d.status,d.buyer_id,a.seller_id INTO v_status,v_buyer,v_seller
 FROM deals d JOIN ads a ON a.ad_id=d.ad_id WHERE d.deal_id=NEW.deal_id;
 IF v_status IS DISTINCT FROM 'completed' THEN
   RAISE EXCEPTION 'Отзыв возможен только по завершённой сделке' USING ERRCODE='check_violation';
 END IF;
 IF NEW.author_id NOT IN (v_buyer,v_seller) THEN
   RAISE EXCEPTION 'Отзыв может оставить только участник сделки' USING ERRCODE='insufficient_privilege';
 END IF;
 RETURN NEW;
END; $$;
DROP TRIGGER IF EXISTS trg_validate_review ON reviews;
CREATE TRIGGER trg_validate_review BEFORE INSERT OR UPDATE ON reviews
FOR EACH ROW EXECUTE FUNCTION validate_review_for_completed_deal();

CREATE OR REPLACE VIEW v_active_ads_by_category AS
SELECT c.category_id,c.name category_name,COUNT(a.ad_id) active_ads_count,
       ROUND(AVG(a.price),2) average_asking_price,MIN(a.price) min_price,MAX(a.price) max_price
FROM categories c LEFT JOIN ads a ON a.category_id=c.category_id AND a.status='active'
GROUP BY c.category_id,c.name;

CREATE OR REPLACE VIEW v_seller_reputation AS
SELECT u.user_id seller_id,COALESCE(p.display_name,u.email) seller_name,
       COUNT(DISTINCT a.ad_id) total_ads,
       COUNT(DISTINCT d.deal_id) FILTER(WHERE d.status='completed') completed_deals,
       ROUND(AVG(r.rating)::numeric,2) average_rating,COUNT(DISTINCT r.review_id) reviews_count
FROM users u LEFT JOIN user_profiles p ON p.user_id=u.user_id
LEFT JOIN ads a ON a.seller_id=u.user_id
LEFT JOIN deals d ON d.ad_id=a.ad_id
LEFT JOIN reviews r ON r.deal_id=d.deal_id
GROUP BY u.user_id,p.display_name,u.email;

DROP MATERIALIZED VIEW IF EXISTS mv_monthly_deal_stats;
CREATE MATERIALIZED VIEW mv_monthly_deal_stats AS
SELECT date_trunc('month',d.created_at)::date month_start,c.category_id,c.name category_name,
       COUNT(*) deals_created,
       COUNT(*) FILTER(WHERE d.status='completed') deals_completed,
       COUNT(*) FILTER(WHERE d.status='cancelled') deals_cancelled,
       ROUND(AVG(d.deal_price),2) average_deal_price,
       ROUND((AVG(EXTRACT(EPOCH FROM(d.completed_at-d.created_at))/3600)
          FILTER(WHERE d.completed_at IS NOT NULL))::numeric,2) avg_completion_hours
FROM deals d JOIN ads a ON a.ad_id=d.ad_id JOIN categories c ON c.category_id=a.category_id
GROUP BY date_trunc('month',d.created_at)::date,c.category_id,c.name
WITH NO DATA;
CREATE UNIQUE INDEX ux_mv_monthly_deal_stats ON mv_monthly_deal_stats(month_start,category_id);
REFRESH MATERIALIZED VIEW mv_monthly_deal_stats;
