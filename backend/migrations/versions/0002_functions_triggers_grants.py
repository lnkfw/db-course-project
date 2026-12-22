from alembic import op


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


UPGRADE_STATEMENTS = [
    """
CREATE OR REPLACE FUNCTION request_deal(
    p_ad_id BIGINT,
    p_buyer_id BIGINT
)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_seller_id BIGINT;
    v_ad_price NUMERIC(12, 2);
    v_ad_status VARCHAR(20);

    v_buyer_active BOOLEAN;
    v_seller_active BOOLEAN;
    v_has_active_deal BOOLEAN;

    v_deal_id BIGINT;
BEGIN
    IF p_ad_id IS NULL THEN
        RAISE EXCEPTION 'ID объявления обязателен'
            USING ERRCODE = 'DB001';
    END IF;

    IF p_buyer_id IS NULL THEN
        RAISE EXCEPTION 'ID покупателя обязателен'
            USING ERRCODE = 'DB002';
    END IF;

    SELECT seller_id, price, status
    INTO v_seller_id, v_ad_price, v_ad_status
    FROM ads
    WHERE ad_id = p_ad_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Объявление с ID ' || p_ad_id::text || ' не найдено',
            ERRCODE = 'DB001';
    END IF;

    SELECT is_active
    INTO v_buyer_active
    FROM users
    WHERE user_id = p_buyer_id;

    IF NOT FOUND OR NOT v_buyer_active THEN
        RAISE EXCEPTION 'Покупатель не найден или неактивен'
            USING ERRCODE = 'DB002';
    END IF;

    IF p_buyer_id = v_seller_id THEN
        RAISE EXCEPTION 'Нельзя создать сделку по собственному объявлению'
            USING ERRCODE = 'DB003';
    END IF;

    SELECT is_active
    INTO v_seller_active
    FROM users
    WHERE user_id = v_seller_id;

    IF NOT FOUND OR NOT v_seller_active THEN
        RAISE EXCEPTION 'Продавец неактивен или не найден'
            USING ERRCODE = 'DB002';
    END IF;

    SELECT EXISTS (
        SELECT 1
        FROM deals
        WHERE ad_id = p_ad_id
          AND status IN ('pending', 'accepted')
    )
    INTO v_has_active_deal;

    IF v_has_active_deal THEN
        RAISE EXCEPTION 'По этому объявлению уже есть активная сделка'
            USING ERRCODE = 'DB004';
    END IF;

    IF v_ad_status <> 'active' THEN
        RAISE EXCEPTION 'Объявление недоступно для покупки'
            USING ERRCODE = 'DB001';
    END IF;

    PERFORM set_config('app.user_id', p_buyer_id::text, true);

    BEGIN
        INSERT INTO deals (ad_id, buyer_id, status, deal_price)
        VALUES (p_ad_id, p_buyer_id, 'pending', v_ad_price)
        RETURNING deal_id INTO v_deal_id;
    EXCEPTION
        WHEN unique_violation THEN
            RAISE EXCEPTION 'По этому объявлению уже есть активная сделка'
                USING ERRCODE = 'DB004';
    END;

    UPDATE ads
    SET status = 'reserved'
    WHERE ad_id = p_ad_id;

    RETURN v_deal_id;
END;
$$
""",
    """
CREATE OR REPLACE FUNCTION accept_deal(
    p_deal_id BIGINT,
    p_actor_id BIGINT
)
RETURNS TEXT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_ad_id BIGINT;
    v_seller_id BIGINT;
    v_ad_status VARCHAR(20);
    v_deal_status VARCHAR(20);
BEGIN
    IF p_deal_id IS NULL THEN
        RAISE EXCEPTION 'ID сделки обязателен'
            USING ERRCODE = 'DB005';
    END IF;

    IF p_actor_id IS NULL THEN
        RAISE EXCEPTION 'ID пользователя обязателен'
            USING ERRCODE = 'DB006';
    END IF;

    SELECT ad_id
    INTO v_ad_id
    FROM deals
    WHERE deal_id = p_deal_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    SELECT seller_id, status
    INTO v_seller_id, v_ad_status
    FROM ads
    WHERE ad_id = v_ad_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Объявление по сделке не найдено'
            USING ERRCODE = 'DB005';
    END IF;

    SELECT status
    INTO v_deal_status
    FROM deals
    WHERE deal_id = p_deal_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    IF p_actor_id <> v_seller_id THEN
        RAISE EXCEPTION 'Принять заявку может только продавец'
            USING ERRCODE = 'DB006';
    END IF;

    IF v_deal_status <> 'pending' THEN
        RAISE EXCEPTION 'Принять можно только заявку в статусе pending'
            USING ERRCODE = 'DB005';
    END IF;

    IF v_ad_status <> 'reserved' THEN
        RAISE EXCEPTION 'Объявление не зарезервировано под сделку'
            USING ERRCODE = 'DB005';
    END IF;

    PERFORM set_config('app.user_id', p_actor_id::text, true);

    UPDATE deals
    SET status = 'accepted',
        accepted_at = NOW()
    WHERE deal_id = p_deal_id;

    RETURN 'accepted';
END;
$$
""",
    """
CREATE OR REPLACE FUNCTION cancel_deal(
    p_deal_id BIGINT,
    p_actor_id BIGINT,
    p_reason TEXT
)
RETURNS TEXT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_ad_id BIGINT;
    v_seller_id BIGINT;
    v_buyer_id BIGINT;
    v_ad_status VARCHAR(20);
    v_deal_status VARCHAR(20);
BEGIN
    IF p_deal_id IS NULL THEN
        RAISE EXCEPTION 'ID сделки обязателен'
            USING ERRCODE = 'DB005';
    END IF;

    IF p_actor_id IS NULL THEN
        RAISE EXCEPTION 'ID пользователя обязателен'
            USING ERRCODE = 'DB006';
    END IF;

    SELECT ad_id
    INTO v_ad_id
    FROM deals
    WHERE deal_id = p_deal_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    SELECT seller_id, status
    INTO v_seller_id, v_ad_status
    FROM ads
    WHERE ad_id = v_ad_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Объявление по сделке не найдено'
            USING ERRCODE = 'DB005';
    END IF;

    SELECT status, buyer_id
    INTO v_deal_status, v_buyer_id
    FROM deals
    WHERE deal_id = p_deal_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    IF p_actor_id <> v_buyer_id AND p_actor_id <> v_seller_id THEN
        RAISE EXCEPTION 'Отменить сделку может только её участник'
            USING ERRCODE = 'DB006';
    END IF;

    IF v_deal_status NOT IN ('pending', 'accepted') THEN
        RAISE EXCEPTION 'Отменить можно только незавершённую сделку'
            USING ERRCODE = 'DB005';
    END IF;

    IF v_ad_status <> 'reserved' THEN
        RAISE EXCEPTION 'Объявление не зарезервировано под сделку'
            USING ERRCODE = 'DB005';
    END IF;

    PERFORM set_config('app.user_id', p_actor_id::text, true);

    UPDATE deals
    SET status = 'cancelled',
        cancelled_at = NOW(),
        cancelled_by_user_id = p_actor_id,
        cancel_reason = NULLIF(BTRIM(p_reason), '')
    WHERE deal_id = p_deal_id;

    UPDATE ads
    SET status = 'active'
    WHERE ad_id = v_ad_id;

    RETURN 'cancelled';
END;
$$
""",
    """
CREATE OR REPLACE FUNCTION confirm_deal(
    p_deal_id BIGINT,
    p_actor_id BIGINT
)
RETURNS TEXT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_ad_id BIGINT;
    v_seller_id BIGINT;
    v_buyer_id BIGINT;
    v_ad_status VARCHAR(20);
    v_deal_status VARCHAR(20);
    v_buyer_confirmed_at TIMESTAMPTZ;
    v_seller_confirmed_at TIMESTAMPTZ;
    v_now TIMESTAMPTZ;
BEGIN
    IF p_deal_id IS NULL THEN
        RAISE EXCEPTION 'ID сделки обязателен'
            USING ERRCODE = 'DB005';
    END IF;

    IF p_actor_id IS NULL THEN
        RAISE EXCEPTION 'ID пользователя обязателен'
            USING ERRCODE = 'DB006';
    END IF;

    SELECT ad_id
    INTO v_ad_id
    FROM deals
    WHERE deal_id = p_deal_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    SELECT seller_id, status
    INTO v_seller_id, v_ad_status
    FROM ads
    WHERE ad_id = v_ad_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Объявление по сделке не найдено'
            USING ERRCODE = 'DB005';
    END IF;

    SELECT status, buyer_id, buyer_confirmed_at, seller_confirmed_at
    INTO v_deal_status, v_buyer_id, v_buyer_confirmed_at, v_seller_confirmed_at
    FROM deals
    WHERE deal_id = p_deal_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    IF p_actor_id <> v_buyer_id AND p_actor_id <> v_seller_id THEN
        RAISE EXCEPTION 'Подтвердить сделку может только её участник'
            USING ERRCODE = 'DB006';
    END IF;

    IF v_deal_status <> 'accepted' THEN
        RAISE EXCEPTION 'Подтвердить можно только принятую сделку'
            USING ERRCODE = 'DB005';
    END IF;

    IF v_ad_status <> 'reserved' THEN
        RAISE EXCEPTION 'Объявление не зарезервировано под сделку'
            USING ERRCODE = 'DB005';
    END IF;

    v_now := NOW();

    IF p_actor_id = v_buyer_id THEN
        IF v_buyer_confirmed_at IS NOT NULL THEN
            RAISE EXCEPTION 'Покупатель уже подтвердил сделку'
                USING ERRCODE = 'DB005';
        END IF;
        v_buyer_confirmed_at := v_now;
    ELSE
        IF v_seller_confirmed_at IS NOT NULL THEN
            RAISE EXCEPTION 'Продавец уже подтвердил сделку'
                USING ERRCODE = 'DB005';
        END IF;
        v_seller_confirmed_at := v_now;
    END IF;

    PERFORM set_config('app.user_id', p_actor_id::text, true);

    IF v_buyer_confirmed_at IS NOT NULL AND v_seller_confirmed_at IS NOT NULL THEN
        UPDATE deals
        SET buyer_confirmed_at = v_buyer_confirmed_at,
            seller_confirmed_at = v_seller_confirmed_at,
            status = 'completed',
            completed_at = v_now
        WHERE deal_id = p_deal_id;

        UPDATE ads
        SET status = 'sold'
        WHERE ad_id = v_ad_id;

        RETURN 'completed';
    END IF;

    UPDATE deals
    SET buyer_confirmed_at = v_buyer_confirmed_at,
        seller_confirmed_at = v_seller_confirmed_at
    WHERE deal_id = p_deal_id;

    RETURN 'accepted';
END;
$$
""",
    """
CREATE OR REPLACE FUNCTION submit_review(
    p_deal_id BIGINT,
    p_author_id BIGINT,
    p_rating INTEGER,
    p_comment TEXT
)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_status VARCHAR(20);
    v_buyer_id BIGINT;
    v_seller_id BIGINT;
    v_review_id BIGINT;
BEGIN
    IF p_deal_id IS NULL THEN
        RAISE EXCEPTION 'ID сделки обязателен'
            USING ERRCODE = 'DB005';
    END IF;

    IF p_author_id IS NULL THEN
        RAISE EXCEPTION 'ID автора отзыва обязателен'
            USING ERRCODE = 'DB006';
    END IF;

    IF p_rating IS NULL OR p_rating < 1 OR p_rating > 5 THEN
        RAISE EXCEPTION 'Оценка должна быть целым числом от 1 до 5'
            USING ERRCODE = 'DB005';
    END IF;

    SELECT d.status, d.buyer_id, a.seller_id
    INTO v_status, v_buyer_id, v_seller_id
    FROM deals d
    JOIN ads a ON a.ad_id = d.ad_id
    WHERE d.deal_id = p_deal_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Сделка с ID ' || p_deal_id::text || ' не найдена',
            ERRCODE = 'DB005';
    END IF;

    IF v_status <> 'completed' THEN
        RAISE EXCEPTION 'Отзыв можно оставить только по завершённой сделке'
            USING ERRCODE = 'DB005';
    END IF;

    IF v_buyer_id = v_seller_id OR (p_author_id <> v_buyer_id AND p_author_id <> v_seller_id) THEN
        RAISE EXCEPTION 'Отзыв может оставить только участник сделки'
            USING ERRCODE = 'DB006';
    END IF;

    PERFORM set_config('app.user_id', p_author_id::text, true);

    BEGIN
        INSERT INTO reviews (deal_id, author_id, rating, comment)
        VALUES (p_deal_id, p_author_id, p_rating, NULLIF(BTRIM(p_comment), ''))
        RETURNING review_id INTO v_review_id;
    EXCEPTION
        WHEN unique_violation THEN
            RAISE EXCEPTION 'Отзыв по этой сделке уже оставлен'
                USING ERRCODE = 'DB007';
    END;

    RETURN v_review_id;
END;
$$
""",
    """
CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$
""",
    """
DROP TRIGGER IF EXISTS trg_ads_set_updated_at ON ads
""",
    """
CREATE TRIGGER trg_ads_set_updated_at
BEFORE UPDATE ON ads
FOR EACH ROW
EXECUTE FUNCTION fn_set_updated_at()
""",
    """
DROP TRIGGER IF EXISTS trg_user_profiles_set_updated_at ON user_profiles
""",
    """
CREATE TRIGGER trg_user_profiles_set_updated_at
BEFORE UPDATE ON user_profiles
FOR EACH ROW
EXECUTE FUNCTION fn_set_updated_at()
""",
    """
CREATE OR REPLACE FUNCTION fn_audit_ads_deals()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_actor_text TEXT;
    v_actor_id BIGINT;
    v_entity_id BIGINT;
    v_old_data JSONB;
    v_new_data JSONB;
BEGIN
    v_actor_text := NULLIF(current_setting('app.user_id', true), '');
    IF v_actor_text IS NOT NULL THEN
        v_actor_id := v_actor_text::BIGINT;
    END IF;

    IF TG_OP = 'INSERT' THEN
        v_new_data := to_jsonb(NEW);
        v_entity_id := (v_new_data ->> TG_ARGV[0])::BIGINT;
    ELSIF TG_OP = 'UPDATE' THEN
        v_old_data := to_jsonb(OLD);
        v_new_data := to_jsonb(NEW);
        v_entity_id := (v_new_data ->> TG_ARGV[0])::BIGINT;
    ELSE
        v_old_data := to_jsonb(OLD);
        v_entity_id := (v_old_data ->> TG_ARGV[0])::BIGINT;
    END IF;

    INSERT INTO audit_log (
        entity_type,
        entity_id,
        operation_type,
        old_data,
        new_data,
        actor_user_id
    )
    VALUES (
        TG_TABLE_NAME,
        v_entity_id,
        TG_OP,
        v_old_data,
        v_new_data,
        v_actor_id
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$
""",
    """
DROP TRIGGER IF EXISTS trg_audit_ads ON ads
""",
    """
CREATE TRIGGER trg_audit_ads
AFTER INSERT OR UPDATE OR DELETE ON ads
FOR EACH ROW
EXECUTE FUNCTION fn_audit_ads_deals('ad_id')
""",
    """
DROP TRIGGER IF EXISTS trg_audit_deals ON deals
""",
    """
CREATE TRIGGER trg_audit_deals
AFTER INSERT OR UPDATE OR DELETE ON deals
FOR EACH ROW
EXECUTE FUNCTION fn_audit_ads_deals('deal_id')
""",
    """
CREATE OR REPLACE FUNCTION fn_messages_read_at_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_actor_text TEXT;
    v_actor_id BIGINT;
    v_buyer_id BIGINT;
    v_seller_id BIGINT;
    v_recipient_id BIGINT;
BEGIN
    IF NEW.message_id IS DISTINCT FROM OLD.message_id
       OR NEW.chat_id IS DISTINCT FROM OLD.chat_id
       OR NEW.sender_id IS DISTINCT FROM OLD.sender_id
       OR NEW.body IS DISTINCT FROM OLD.body
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at THEN
        RAISE EXCEPTION 'В сообщении можно изменить только read_at'
            USING ERRCODE = 'DB006';
    END IF;

    IF OLD.read_at IS NOT NULL THEN
        RAISE EXCEPTION 'Сообщение уже отмечено прочитанным'
            USING ERRCODE = 'DB005';
    END IF;

    IF NEW.read_at IS NULL THEN
        RAISE EXCEPTION 'Нельзя сбросить отметку о прочтении'
            USING ERRCODE = 'DB005';
    END IF;

    IF NEW.read_at < OLD.sent_at THEN
        RAISE EXCEPTION 'Время прочтения не может быть раньше времени отправки'
            USING ERRCODE = 'DB005';
    END IF;

    v_actor_text := NULLIF(current_setting('app.user_id', true), '');
    IF v_actor_text IS NULL THEN
        RAISE EXCEPTION 'Не указан пользователь, отмечающий сообщение прочитанным'
            USING ERRCODE = 'DB006';
    END IF;
    v_actor_id := v_actor_text::BIGINT;

    SELECT c.buyer_id, a.seller_id
    INTO v_buyer_id, v_seller_id
    FROM chats c
    JOIN ads a ON a.ad_id = c.ad_id
    WHERE c.chat_id = OLD.chat_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Чат сообщения не найден'
            USING ERRCODE = 'DB005';
    END IF;

    IF OLD.sender_id = v_buyer_id THEN
        v_recipient_id := v_seller_id;
    ELSIF OLD.sender_id = v_seller_id THEN
        v_recipient_id := v_buyer_id;
    ELSE
        RAISE EXCEPTION 'Отправитель не является участником чата'
            USING ERRCODE = 'DB006';
    END IF;

    IF v_actor_id <> v_recipient_id OR v_actor_id = OLD.sender_id THEN
        RAISE EXCEPTION 'Отметить сообщение прочитанным может только получатель'
            USING ERRCODE = 'DB006';
    END IF;

    RETURN NEW;
END;
$$
""",
    """
DROP TRIGGER IF EXISTS trg_messages_read_at_guard ON messages
""",
    """
CREATE TRIGGER trg_messages_read_at_guard
BEFORE UPDATE ON messages
FOR EACH ROW
EXECUTE FUNCTION fn_messages_read_at_guard()
""",
    """
CREATE OR REPLACE FUNCTION fn_ads_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $$
BEGIN
    IF NEW.ad_id IS DISTINCT FROM OLD.ad_id
       OR NEW.seller_id IS DISTINCT FROM OLD.seller_id
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'Идентификатор, продавец и дата создания объявления неизменяемы'
            USING ERRCODE = 'DB006';
    END IF;

    IF OLD.status IN ('reserved', 'sold') THEN
        IF NEW.title IS DISTINCT FROM OLD.title
           OR NEW.description IS DISTINCT FROM OLD.description
           OR NEW.price IS DISTINCT FROM OLD.price
           OR NEW.category_id IS DISTINCT FROM OLD.category_id THEN
            RAISE EXCEPTION USING
                MESSAGE = 'Объявление в статусе ' || OLD.status || ' нельзя редактировать',
                ERRCODE = 'DB005';
        END IF;
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status THEN
        IF NOT (
            (OLD.status = 'active' AND NEW.status IN ('hidden', 'reserved'))
            OR (OLD.status = 'hidden' AND NEW.status = 'active')
            OR (OLD.status = 'reserved' AND NEW.status IN ('active', 'sold'))
        ) THEN
            RAISE EXCEPTION USING
                MESSAGE = 'Недопустимый переход статуса объявления: ' || OLD.status || ' -> ' || NEW.status,
                ERRCODE = 'DB005';
        END IF;
    END IF;

    RETURN NEW;
END;
$$
""",
    """
DROP TRIGGER IF EXISTS trg_ads_guard ON ads
""",
    """
CREATE TRIGGER trg_ads_guard
BEFORE UPDATE ON ads
FOR EACH ROW
EXECUTE FUNCTION fn_ads_guard()
""",
    """
CREATE OR REPLACE FUNCTION fn_deals_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $$
BEGIN
    IF NEW.deal_id IS DISTINCT FROM OLD.deal_id
       OR NEW.ad_id IS DISTINCT FROM OLD.ad_id
       OR NEW.buyer_id IS DISTINCT FROM OLD.buyer_id
       OR NEW.deal_price IS DISTINCT FROM OLD.deal_price
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'Идентификатор, объявление, покупатель, цена и дата создания сделки неизменяемы'
            USING ERRCODE = 'DB006';
    END IF;

    IF OLD.status = 'pending' THEN
        IF NEW.status = 'pending' THEN
            IF to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
                RAISE EXCEPTION 'Заявку в статусе pending можно только принять или отменить'
                    USING ERRCODE = 'DB005';
            END IF;
        ELSIF NEW.status = 'accepted' THEN
            IF NEW.accepted_at IS NULL
               OR NEW.buyer_confirmed_at IS NOT NULL
               OR NEW.seller_confirmed_at IS NOT NULL
               OR NEW.completed_at IS NOT NULL
               OR NEW.cancelled_at IS NOT NULL
               OR NEW.cancelled_by_user_id IS NOT NULL
               OR NEW.cancel_reason IS NOT NULL THEN
                RAISE EXCEPTION 'Некорректные данные при принятии заявки'
                    USING ERRCODE = 'DB005';
            END IF;
        ELSIF NEW.status = 'cancelled' THEN
            IF NEW.cancelled_at IS NULL
               OR NEW.cancelled_by_user_id IS NULL
               OR NEW.completed_at IS NOT NULL
               OR NEW.accepted_at IS DISTINCT FROM OLD.accepted_at
               OR NEW.buyer_confirmed_at IS NOT NULL
               OR NEW.seller_confirmed_at IS NOT NULL THEN
                RAISE EXCEPTION 'Некорректные данные при отмене заявки'
                    USING ERRCODE = 'DB005';
            END IF;
        ELSE
            RAISE EXCEPTION USING
                MESSAGE = 'Недопустимый переход статуса сделки: ' || OLD.status || ' -> ' || NEW.status,
                ERRCODE = 'DB005';
        END IF;
    ELSIF OLD.status = 'accepted' THEN
        IF NEW.status = 'accepted' THEN
            IF NEW.accepted_at IS DISTINCT FROM OLD.accepted_at
               OR NEW.completed_at IS NOT NULL
               OR NEW.cancelled_at IS DISTINCT FROM OLD.cancelled_at
               OR NEW.cancelled_by_user_id IS DISTINCT FROM OLD.cancelled_by_user_id
               OR NEW.cancel_reason IS DISTINCT FROM OLD.cancel_reason
               OR (OLD.buyer_confirmed_at IS NOT NULL AND NEW.buyer_confirmed_at IS DISTINCT FROM OLD.buyer_confirmed_at)
               OR (OLD.seller_confirmed_at IS NOT NULL AND NEW.seller_confirmed_at IS DISTINCT FROM OLD.seller_confirmed_at) THEN
                RAISE EXCEPTION 'Некорректное изменение принятой сделки'
                    USING ERRCODE = 'DB005';
            END IF;
        ELSIF NEW.status = 'completed' THEN
            IF NEW.buyer_confirmed_at IS NULL
               OR NEW.seller_confirmed_at IS NULL
               OR NEW.completed_at IS NULL
               OR NEW.accepted_at IS DISTINCT FROM OLD.accepted_at
               OR NEW.cancelled_at IS DISTINCT FROM OLD.cancelled_at
               OR NEW.cancelled_by_user_id IS DISTINCT FROM OLD.cancelled_by_user_id
               OR NEW.cancel_reason IS DISTINCT FROM OLD.cancel_reason
               OR (OLD.buyer_confirmed_at IS NOT NULL AND NEW.buyer_confirmed_at IS DISTINCT FROM OLD.buyer_confirmed_at)
               OR (OLD.seller_confirmed_at IS NOT NULL AND NEW.seller_confirmed_at IS DISTINCT FROM OLD.seller_confirmed_at) THEN
                RAISE EXCEPTION 'Для завершения сделки нужны подтверждения обеих сторон'
                    USING ERRCODE = 'DB005';
            END IF;
        ELSIF NEW.status = 'cancelled' THEN
            IF NEW.cancelled_at IS NULL
               OR NEW.cancelled_by_user_id IS NULL
               OR NEW.completed_at IS NOT NULL
               OR NEW.accepted_at IS DISTINCT FROM OLD.accepted_at
               OR NEW.buyer_confirmed_at IS DISTINCT FROM OLD.buyer_confirmed_at
               OR NEW.seller_confirmed_at IS DISTINCT FROM OLD.seller_confirmed_at THEN
                RAISE EXCEPTION 'Некорректные данные при отмене принятой сделки'
                    USING ERRCODE = 'DB005';
            END IF;
        ELSE
            RAISE EXCEPTION USING
                MESSAGE = 'Недопустимый переход статуса сделки: ' || OLD.status || ' -> ' || NEW.status,
                ERRCODE = 'DB005';
        END IF;
    ELSE
        IF NEW.status IS DISTINCT FROM OLD.status
           OR to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
            RAISE EXCEPTION 'Завершённую или отменённую сделку нельзя изменять'
                USING ERRCODE = 'DB005';
        END IF;
    END IF;

    RETURN NEW;
END;
$$
""",
    """
DROP TRIGGER IF EXISTS trg_deals_guard ON deals
""",
    """
CREATE TRIGGER trg_deals_guard
BEFORE UPDATE ON deals
FOR EACH ROW
EXECUTE FUNCTION fn_deals_guard()
""",
    """
CREATE OR REPLACE FUNCTION fn_reviews_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_status VARCHAR(20);
    v_buyer_id BIGINT;
    v_seller_id BIGINT;
BEGIN
    SELECT d.status, d.buyer_id, a.seller_id
    INTO v_status, v_buyer_id, v_seller_id
    FROM deals d
    JOIN ads a ON a.ad_id = d.ad_id
    WHERE d.deal_id = NEW.deal_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Сделка для отзыва не найдена'
            USING ERRCODE = 'DB005';
    END IF;

    IF v_status <> 'completed' THEN
        RAISE EXCEPTION 'Отзыв можно оставить только по завершённой сделке'
            USING ERRCODE = 'DB005';
    END IF;

    IF v_buyer_id = v_seller_id
       OR (NEW.author_id <> v_buyer_id AND NEW.author_id <> v_seller_id) THEN
        RAISE EXCEPTION 'Отзыв может оставить только участник сделки'
            USING ERRCODE = 'DB006';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF NEW.review_id IS DISTINCT FROM OLD.review_id
           OR NEW.deal_id IS DISTINCT FROM OLD.deal_id
           OR NEW.author_id IS DISTINCT FROM OLD.author_id
           OR NEW.rating IS DISTINCT FROM OLD.rating
           OR NEW.comment IS DISTINCT FROM OLD.comment
           OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
            RAISE EXCEPTION 'Отзыв нельзя изменять'
                USING ERRCODE = 'DB006';
        END IF;
    END IF;

    RETURN NEW;
END;
$$
""",
    """
DROP TRIGGER IF EXISTS trg_reviews_guard ON reviews
""",
    """
CREATE TRIGGER trg_reviews_guard
BEFORE INSERT OR UPDATE ON reviews
FOR EACH ROW
EXECUTE FUNCTION fn_reviews_guard()
""",
    """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ads_app') THEN
        CREATE ROLE ads_app
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION
            NOBYPASSRLS;
    END IF;
END;
$$
""",
    """
DO $$
BEGIN
    EXECUTE 'GRANT CONNECT ON DATABASE ' || quote_ident(current_database()) || ' TO ads_app';
END;
$$
""",
    """
GRANT USAGE ON SCHEMA public TO ads_app
""",
    """
REVOKE ALL PRIVILEGES ON TABLE
    users,
    user_profiles,
    categories,
    ads,
    ad_images,
    favorites,
    chats,
    messages,
    deals,
    reviews,
    audit_log
FROM ads_app
""",
    """
GRANT SELECT, INSERT ON users TO ads_app
""",
    """
GRANT UPDATE (email, password_hash) ON users TO ads_app
""",
    """
GRANT SELECT, INSERT ON user_profiles TO ads_app
""",
    """
GRANT UPDATE (display_name, phone, city, avatar_url, updated_at) ON user_profiles TO ads_app
""",
    """
GRANT SELECT ON categories TO ads_app
""",
    """
GRANT SELECT, INSERT ON ads TO ads_app
""",
    """
GRANT UPDATE (title, description, price, category_id, status, updated_at) ON ads TO ads_app
""",
    """
GRANT SELECT, INSERT, UPDATE, DELETE ON ad_images TO ads_app
""",
    """
GRANT SELECT, INSERT, DELETE ON favorites TO ads_app
""",
    """
GRANT SELECT, INSERT ON chats TO ads_app
""",
    """
GRANT SELECT, INSERT ON messages TO ads_app
""",
    """
GRANT UPDATE (read_at) ON messages TO ads_app
""",
    """
GRANT SELECT ON deals TO ads_app
""",
    """
GRANT SELECT ON reviews TO ads_app
""",
    """
GRANT SELECT ON audit_log TO ads_app
""",
    """
REVOKE ALL PRIVILEGES ON SEQUENCE
    users_user_id_seq,
    ads_ad_id_seq,
    ad_images_image_id_seq,
    chats_chat_id_seq,
    messages_message_id_seq
FROM ads_app
""",
    """
GRANT USAGE, SELECT ON SEQUENCE
    users_user_id_seq,
    ads_ad_id_seq,
    ad_images_image_id_seq,
    chats_chat_id_seq,
    messages_message_id_seq
TO ads_app
""",
    """
REVOKE ALL ON FUNCTION request_deal(BIGINT, BIGINT) FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION accept_deal(BIGINT, BIGINT) FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION cancel_deal(BIGINT, BIGINT, TEXT) FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION confirm_deal(BIGINT, BIGINT) FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION submit_review(BIGINT, BIGINT, INTEGER, TEXT) FROM PUBLIC
""",
    """
GRANT EXECUTE ON FUNCTION request_deal(BIGINT, BIGINT) TO ads_app
""",
    """
GRANT EXECUTE ON FUNCTION accept_deal(BIGINT, BIGINT) TO ads_app
""",
    """
GRANT EXECUTE ON FUNCTION cancel_deal(BIGINT, BIGINT, TEXT) TO ads_app
""",
    """
GRANT EXECUTE ON FUNCTION confirm_deal(BIGINT, BIGINT) TO ads_app
""",
    """
GRANT EXECUTE ON FUNCTION submit_review(BIGINT, BIGINT, INTEGER, TEXT) TO ads_app
""",
    """
REVOKE ALL ON FUNCTION fn_set_updated_at() FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION fn_audit_ads_deals() FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION fn_messages_read_at_guard() FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION fn_ads_guard() FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION fn_deals_guard() FROM PUBLIC
""",
    """
REVOKE ALL ON FUNCTION fn_reviews_guard() FROM PUBLIC
""",
]


DOWNGRADE_STATEMENTS = [
    """
DROP TRIGGER IF EXISTS trg_audit_ads ON ads
""",
    """
DROP TRIGGER IF EXISTS trg_audit_deals ON deals
""",
    """
DROP TRIGGER IF EXISTS trg_ads_set_updated_at ON ads
""",
    """
DROP TRIGGER IF EXISTS trg_user_profiles_set_updated_at ON user_profiles
""",
    """
DROP TRIGGER IF EXISTS trg_messages_read_at_guard ON messages
""",
    """
DROP TRIGGER IF EXISTS trg_ads_guard ON ads
""",
    """
DROP TRIGGER IF EXISTS trg_deals_guard ON deals
""",
    """
DROP TRIGGER IF EXISTS trg_reviews_guard ON reviews
""",
    """
DROP FUNCTION IF EXISTS submit_review(BIGINT, BIGINT, INTEGER, TEXT)
""",
    """
DROP FUNCTION IF EXISTS confirm_deal(BIGINT, BIGINT)
""",
    """
DROP FUNCTION IF EXISTS cancel_deal(BIGINT, BIGINT, TEXT)
""",
    """
DROP FUNCTION IF EXISTS accept_deal(BIGINT, BIGINT)
""",
    """
DROP FUNCTION IF EXISTS request_deal(BIGINT, BIGINT)
""",
    """
DROP FUNCTION IF EXISTS fn_reviews_guard()
""",
    """
DROP FUNCTION IF EXISTS fn_deals_guard()
""",
    """
DROP FUNCTION IF EXISTS fn_ads_guard()
""",
    """
DROP FUNCTION IF EXISTS fn_messages_read_at_guard()
""",
    """
DROP FUNCTION IF EXISTS fn_audit_ads_deals()
""",
    """
DROP FUNCTION IF EXISTS fn_set_updated_at()
""",
    """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ads_app') THEN
        EXECUTE 'REVOKE CONNECT ON DATABASE ' || quote_ident(current_database()) || ' FROM ads_app';
        DROP OWNED BY ads_app;
        DROP ROLE ads_app;
    END IF;
END;
$$
""",
]


def _execute_statements(statements) -> None:
    bind = op.get_bind()
    for statement in statements:
        bind.exec_driver_sql(statement)


def upgrade() -> None:
    _execute_statements(UPGRADE_STATEMENTS)


def downgrade() -> None:
    _execute_statements(DOWNGRADE_STATEMENTS)
