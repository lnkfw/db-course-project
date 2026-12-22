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
$$;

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
$$;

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
$$;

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
$$;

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
$$;
