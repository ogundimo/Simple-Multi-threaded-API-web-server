from dataclasses import dataclass
from typing import Optional

@dataclass
class User:
    user: str
    password: str
    id: Optional[int] = None

    def to_api_dict(self) -> dict:
        return {"user": self.user, "pass": self.password, "id": self.id}
