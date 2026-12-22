CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_ads_set_updated_at ON ads;
CREATE TRIGGER trg_ads_set_updated_at
BEFORE UPDATE ON ads
FOR EACH ROW
EXECUTE FUNCTION fn_set_updated_at();

DROP TRIGGER IF EXISTS trg_user_profiles_set_updated_at ON user_profiles;
CREATE TRIGGER trg_user_profiles_set_updated_at
BEFORE UPDATE ON user_profiles
FOR EACH ROW
EXECUTE FUNCTION fn_set_updated_at();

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
$$;

DROP TRIGGER IF EXISTS trg_audit_ads ON ads;
CREATE TRIGGER trg_audit_ads
AFTER INSERT OR UPDATE OR DELETE ON ads
FOR EACH ROW
EXECUTE FUNCTION fn_audit_ads_deals('ad_id');

DROP TRIGGER IF EXISTS trg_audit_deals ON deals;
CREATE TRIGGER trg_audit_deals
AFTER INSERT OR UPDATE OR DELETE ON deals
FOR EACH ROW
EXECUTE FUNCTION fn_audit_ads_deals('deal_id');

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
$$;

DROP TRIGGER IF EXISTS trg_messages_read_at_guard ON messages;
CREATE TRIGGER trg_messages_read_at_guard
BEFORE UPDATE ON messages
FOR EACH ROW
EXECUTE FUNCTION fn_messages_read_at_guard();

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
$$;

DROP TRIGGER IF EXISTS trg_ads_guard ON ads;
CREATE TRIGGER trg_ads_guard
BEFORE UPDATE ON ads
FOR EACH ROW
EXECUTE FUNCTION fn_ads_guard();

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
$$;

DROP TRIGGER IF EXISTS trg_deals_guard ON deals;
CREATE TRIGGER trg_deals_guard
BEFORE UPDATE ON deals
FOR EACH ROW
EXECUTE FUNCTION fn_deals_guard();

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
$$;

DROP TRIGGER IF EXISTS trg_reviews_guard ON reviews;
CREATE TRIGGER trg_reviews_guard
BEFORE INSERT OR UPDATE ON reviews
FOR EACH ROW
EXECUTE FUNCTION fn_reviews_guard();
