from typing import Annotated, Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


PositiveDocId = Annotated[int, Field(gt=0, le=2**31 - 1)]
DocumentIdList = Annotated[list[PositiveDocId], Field(min_length=1)]


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    document_type: str
    status: str
    page_count: int
    uploaded_at: datetime


class ProcessResponse(BaseModel):
    document_id: int
    status: str
    chunks_created: int


class DecisionRequest(BaseModel):
    document_ids: DocumentIdList
    decision_type: str = Field(..., min_length=1, max_length=64)
    question: str = Field(..., min_length=1, max_length=8000)
    rules: Optional[dict] = None


class Citation(BaseModel):
    document_id: int
    chunk_index: int
    page_number: Optional[int]
    excerpt: str
    relevance_score: float


class DecisionResponse(BaseModel):
    decision: str
    confidence: float
    reasoning: str
    citations: list[Citation]
    rules_applied: list[str]
    flags: list[str]


class QuestionRequest(BaseModel):
    document_ids: DocumentIdList
    question: str = Field(..., min_length=1, max_length=8000)


class QuestionResponse(BaseModel):
    answer: str
    citations: list[Citation]
