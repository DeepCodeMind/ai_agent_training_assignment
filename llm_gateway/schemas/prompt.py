from typing import Optional

from pydantic import BaseModel


class PromptTemplateCreate(BaseModel):
    name: str
    template: str
    variables: list[str] = []


class PromptTemplateUpdate(BaseModel):
    template: Optional[str] = None
    variables: Optional[list[str]] = None


class PromptTemplate(BaseModel):
    id: int
    name: str
    version: int
    template: str
    variables: list[str]
    created_at: str

    class Config:
        from_attributes = True


class PromptRenderRequest(BaseModel):
    variables: dict[str, str]
