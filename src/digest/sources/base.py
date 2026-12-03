from datetime import datetime
from typing import Protocol

from digest.models import Item


class Source(Protocol):
    name: str

    def fetch(self, since: datetime) -> list[Item]: ...
