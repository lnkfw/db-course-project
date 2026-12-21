from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .routers import ads, auth, categories, chats, deals, favorites, media, profiles, reviews


app = FastAPI(
    title="Площадка объявлений",
    description="Курсовой проект по дисциплине Базы данных",
    version="1.0.0"
)


@app.middleware("http")
async def local_catalog_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Catalog"] = "catalog-v6"
    response.headers["Cache-Control"] = "no-store"
    return response


frontend = Path(__file__).resolve().parents[2] / "frontend"
app.include_router(media.router)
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
