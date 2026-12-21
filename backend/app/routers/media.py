from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps

from .auth import current_user
from ..services.images import owners

router = APIRouter(tags=["Фотографии"])
# Срок хранения совпадает со сроком жизни временного каталога объявлений.
storage = TemporaryDirectory(prefix="catalog-")
directory = Path(storage.name)
@router.post("/api/v1/images", status_code=201)
def upload_image(file: UploadFile, uid: int = Depends(current_user)):
    if file.size is None or file.size > 8 * 1024 * 1024:
        raise HTTPException(413, "Максимальный размер фотографии — 8 МБ")
    try:
        with Image.open(file.file, formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > 25_000_000:
                raise HTTPException(413, "Разрешение фотографии превышает 25 мегапикселей")
            source.thumbnail((1920, 1920))
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.info.clear()
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(422, "Не удалось прочитать изображение. Выберите JPEG, PNG или WebP.")
    name = uuid4().hex + ".webp"
    image.save(directory / name, "WEBP", quality=87)
    url = "/media/" + name
    owners[url] = uid
    return {"url": url}


@router.get("/media/{name}", include_in_schema=False)
def get_image(name: str):
    if "/media/" + name not in owners:
        raise HTTPException(404, "Фотография не найдена")
    return FileResponse(directory / name, media_type="image/webp")
