from .common import Input


class CancelInput(Input):
    reason: str | None = None
