from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..app.core.database import SessionLocal, set_actor
from ..app.models import Category, User, UserProfile
from ..app.schemas.category import CategoryResponse
from ..app.schemas.user import ProfileResponse, UserResponse


def register(email, hashed, name):
    try:
        with SessionLocal.begin() as db:
            user = User(email=email, password_hash=hashed)
            db.add(user)
            db.flush()
            set_actor(db, user.user_id)
            db.add(UserProfile(user_id=user.user_id, display_name=name))
            return user.user_id
    except IntegrityError as exc:
        if exc.orig.sqlstate == "23505":
            raise HTTPException(409, "Эта почта уже зарегистрирована") from exc
        raise


def credentials_for(email):
    with SessionLocal() as db:
        return db.execute(select(User.user_id, User.password_hash).where(
            func.lower(User.email) == email.lower()
        )).first()


def update_profile(uid, changes):
    try:
        with SessionLocal.begin() as db:
            set_actor(db, uid)
            profile = db.get(UserProfile, uid, with_for_update=True)
            if profile is None:
                raise HTTPException(404, "Профиль не найден")
            for key in {"display_name", "phone", "city", "avatar_url"} & changes.keys():
                setattr(profile, key, changes[key])
            profile.updated_at = func.now()
            db.flush()
            return ProfileResponse.model_validate(profile)
    except IntegrityError as exc:
        if exc.orig.sqlstate == "23505":
            raise HTTPException(409, "Этот номер телефона уже используется") from exc
        raise


def get_user(uid):
    with SessionLocal() as db:
        user = db.get(User, uid)
        return UserResponse.model_validate(user) if user else None


def get_profile(uid):
    with SessionLocal() as db:
        profile = db.get(UserProfile, uid)
        if profile is None:
            raise HTTPException(404, "Профиль не найден")
        return ProfileResponse.model_validate(profile)


def active_categories():
    with SessionLocal() as db:
        rows = db.scalars(select(Category).where(Category.is_active).order_by(Category.category_id))
        return [CategoryResponse.model_validate(row) for row in rows]
