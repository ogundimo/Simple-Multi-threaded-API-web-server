# message.py
from dataclasses import dataclass
from typing import Optional

@dataclass
class Message:
    author: str
    msg: str
    time: int              # ns since epoch
    id: Optional[int] = None

    def to_api_dict(self) -> dict:
        # Strict API shape
        return {"id": self.id, "time": self.time, "author": self.author, "msg": self.msg}
