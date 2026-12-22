from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from fastapi.staticfiles import StaticFiles

from .routers import ads, auth, categories, chats, deals, favorites, media, profiles, reports, reviews


app = FastAPI(
    title="Площадка объявлений",
    description="Курсовой проект по дисциплине Базы данных",
    version="1.0.0"
)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    code = getattr(getattr(exc, "orig", None), "sqlstate", None)
    errors = {
        "DB001": (409, "Объявление недоступно"),
        "DB002": (403, "Участник сделки неактивен"),
        "DB003": (403, "Действие недоступно для этого пользователя"),
        "DB004": (409, "Уже есть активная сделка"),
        "DB005": (409, "Действие невозможно в текущем состоянии"),
        "DB006": (422, "Проверьте данные операции"),
        "DB007": (409, "Конфликт данных"),
        "23505": (409, "Такая запись уже существует"),
        "23503": (409, "Связанная запись недоступна"),
        "23514": (422, "Нарушено ограничение данных"),
        "22003": (422, "Число выходит за допустимые границы"),
        "40001": (409, "Данные изменились. Повторите попытку"),
        "40P01": (409, "Конфликт операций. Повторите попытку"),
    }
    if code in errors:
        status, message = errors[code]
        return JSONResponse(status_code=status, content={"detail": message})
    return JSONResponse(status_code=503, content={"detail": "Ошибка базы данных. Повторите попытку позже."})


@app.middleware("http")
async def local_catalog_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Catalog"] = "catalog-v6"
    response.headers["Cache-Control"] = "no-store"
    return response


frontend = Path(__file__).resolve().parents[2] / "frontend"
app.include_router(media.router)
app.include_router(reports.router, prefix="/api/v1")
app.include_router(favorites.router, prefix="/api/v1")
app.include_router(chats.router, prefix="/api/v1")
app.include_router(deals.router, prefix="/api/v1")
app.include_router(reviews.router, prefix="/api/v1")
app.include_router(profiles.router, prefix="/api/v1")
app.include_router(ads.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")


app.mount("/static", StaticFiles(directory=frontend), name="static")


@app.get("/", include_in_schema=False)
def root():
    return FileResponse(frontend / "index.html")
