"""
Pydantic schemas for case management
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from uuid import UUID


class CaseBase(BaseModel):
    case_number: str = Field(..., min_length=1, max_length=50)
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    crime_type: Optional[str] = None
    status: str = Field(default="open")
    priority: int = Field(default=3, ge=1, le=5)
    assigned_officer: Optional[str] = None


class CaseCreate(CaseBase):
    pass


class CaseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[int] = Field(None, ge=1, le=5)
    assigned_officer: Optional[str] = None


class CaseResponse(CaseBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class CaseListResponse(BaseModel):
    total: int
    cases: List[CaseResponse]
    page: int
    page_size: int