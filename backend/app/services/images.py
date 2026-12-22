import os
import re
from pathlib import Path

from fastapi import HTTPException


directory = Path(os.getenv("UPLOAD_DIR", Path(__file__).resolve().parents[3] / "uploads"))
directory.mkdir(parents=True, exist_ok=True)



def image_exists(name: str) -> bool:
    return bool(re.fullmatch(r"[a-f0-9]{32}\.webp", name)) and (directory / name).is_file()


def save_owner(name: str, uid: int):
    (directory / (name + ".owner")).write_text(f"postgres:{uid}", encoding="ascii")


def check_images(urls: list[str], uid: int) -> None:
    for url in urls:
        name = url.removeprefix("/media/")
        if url.startswith("/media/") and image_exists(name):
            owner = directory / (name + ".owner")
            if owner.is_file() and owner.read_text(encoding="ascii") == f"postgres:{uid}":
                continue
        raise HTTPException(422, "Выберите свои фотографии заново")
