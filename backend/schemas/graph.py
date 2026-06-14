"""
Pydantic schemas for graph operations
"""
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class NetworkNode(BaseModel):
    id: str
    label: str
    group: str
    title: Optional[str] = None


class NetworkEdge(BaseModel):
    source: str = Field(alias="from")
    target: str = Field(alias="to")
    label: str
    title: Optional[str] = None

    class Config:
        populate_by_name = True


class NetworkGraph(BaseModel):
    nodes: List[NetworkNode]
    edges: List[NetworkEdge]


class PathFindRequest(BaseModel):
    source_id: str
    target_id: str


class PathResponse(BaseModel):
    nodes: List[Dict[str, Any]]
    relationships: List[str]
    path_length: int
    confidence: float


class SyndicateMember(BaseModel):
    person_id: str
    name: str
    connection_count: int
    connected_ids: List[str]


class SyndicateDetectionRequest(BaseModel):
    min_connections: int = Field(default=3, ge=2)


class Syndicate(BaseModel):
    members: List[SyndicateMember]
    primary_activity: Optional[str] = None
    confidence_score: float = 0.0
