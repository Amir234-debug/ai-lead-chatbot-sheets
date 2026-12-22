from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
Status = Literal["New", "Contacted", "Converted"]
Score = Literal["Cold", "Warm", "Hot"]


class Service(BaseModel):
    name: Text
    keywords: Text
    pricing: Text


class FAQ(BaseModel):
    question: Text
    answer: Text


class Knowledge(BaseModel):
    name: Text
    contact: Text
    services: list[Service] = Field(min_length=1, max_length=30)
    faqs: list[FAQ] = Field(max_length=60)


class Chat(BaseModel):
    message: Text
    session_id: UUID | None = None


class Extraction(BaseModel):
    reply: str
    name: str
    phone: str
    email: str
    service: str
    budget: str
    timeline: str
    summary: str
    score: Score


class ChatResult(Extraction):
    session_id: UUID
    source: str
    fallback: bool


class Update(BaseModel):
    status: Status
