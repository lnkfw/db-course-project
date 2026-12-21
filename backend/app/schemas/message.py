from pydantic import Field

from .common import Input


class MessageInput(Input):
    text: str = Field(min_length=1, max_length=2000)
