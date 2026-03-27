from dataclasses import dataclass
from typing import List

@dataclass
class ChatRequest:
    user_id: int
    session_id: int
    message_id: int
    project_id: int
    ruler_list: List[str]
    is_stream: bool
    user_query: str
    token: str
