from fastapi import HTTPException

owners: dict[str, int] = {}


def check_images(urls: list[str], uid: int) -> None:
    if any(owners.get(url) != uid for url in urls):
        raise HTTPException(422, "Выберите свои фотографии заново")


