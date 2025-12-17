#!/usr/bin/env python3
"""
Pydantic models for comparison retrieval API.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime

from pydantic import BaseModel, Field


class FieldValidation(BaseModel):
    """Validation result for a single field."""
    ack_value: Optional[Any] = Field(None, description="Value from acknowledgment")
    po_value: Optional[Any] = Field(None, description="Value from purchase order")
    match: bool = Field(..., description="Whether values match")
    discrepancy_type: Optional[str] = Field(None, description="Type of discrepancy if mismatch")
    semantic_similarity: Optional[float] = Field(None, description="Semantic similarity score if applicable")


class HeaderValidation(BaseModel):
    """Header validation fields."""
    acknowledgement_total: Optional[FieldValidation] = Field(None, alias="acknowledgement_total")
    arrival_date: Optional[FieldValidation] = Field(None, alias="arrival_date")
    dealer_ship_to_address: Optional[FieldValidation] = Field(None, alias="dealer_ship_to_address")
    po_number: Optional[FieldValidation] = Field(None, alias="po_number")
    ship_date: Optional[FieldValidation] = Field(None, alias="ship_date")
    vendor_name: Optional[FieldValidation] = Field(None, alias="vendor_name")

    class Config:
        populate_by_name = True


class LineItemValidation(BaseModel):
    """Line item validation fields."""
    line_number: int = Field(..., description="Line item number (1-based)")
    qty: Optional[FieldValidation] = None
    product_number: Optional[FieldValidation] = Field(None, alias="product_number")
    product_desc: Optional[FieldValidation] = Field(None, alias="product_desc")
    option_number: Optional[FieldValidation] = Field(None, alias="option_number")
    option_desc: Optional[FieldValidation] = Field(None, alias="option_desc")
    option_group: Optional[FieldValidation] = Field(None, alias="option_group")
    tag_1: Optional[FieldValidation] = None
    tag_2: Optional[FieldValidation] = None
    tag_3: Optional[FieldValidation] = None
    tag_4: Optional[FieldValidation] = None
    tag_5: Optional[FieldValidation] = None
    cost: Optional[FieldValidation] = None
    ship_date: Optional[FieldValidation] = Field(None, alias="ship_date")
    total_cost: Optional[FieldValidation] = Field(None, alias="total_cost")

    class Config:
        populate_by_name = True


class DiscrepancyItem(BaseModel):
    """Discrepancy item from database."""
    discrepancy_id: int
    field_path: str
    po_value: Optional[str]
    poa_value: Optional[str]
    discrepancy_type: str
    semantic_similarity: Optional[float]
    days_difference: Optional[int]


class SemanticMatchItem(BaseModel):
    """Semantic match item from database."""
    match_id: int
    field_path: str
    po_value: Optional[str]
    poa_value: Optional[str]
    semantic_similarity: float
    threshold: float
    result: str


class ComparisonRetrievalResponse(BaseModel):
    """Response model for comparison retrieval."""
    report_id: int = Field(..., description="Database report ID")
    po_document_id: str = Field(..., description="PO number/document ID")
    ack_document_id: str = Field(..., description="Ack number/document ID")
    tenant_id: Optional[int] = Field(None, description="Tenant identifier")
    status: str = Field(..., description="Comparison status")
    similarity_score: float = Field(..., description="Overall similarity score (0-1)")
    total_fields_compared: int = Field(..., description="Total number of fields compared")
    comparison_method: str = Field(..., description="Comparison method used")
    start_datetime: Optional[str] = Field(None, description="Comparison start time (ISO format)")
    end_datetime: Optional[str] = Field(None, description="Comparison end time (ISO format)")
    header_validation: Dict[str, Any] = Field(..., description="Header field validation results")
    line_items_validation: List[Dict[str, Any]] = Field(..., description="Line item validation results")
    unmatched_line_items: List[Dict[str, Any]] = Field(default_factory=list, description="Unmatched line items")
    all_discrepancies: List[Dict[str, Any]] = Field(..., description="All discrepancies found")
    semantic_matches: List[Dict[str, Any]] = Field(..., description="Semantic matches found")

    class Config:
        json_schema_extra = {
            "example": {
                "report_id": 123,
                "po_document_id": "PO-2024-1001",
                "ack_document_id": "ACK-2024-1001",
                "tenant_id": 1001,
                "status": "Needs User Review",
                "similarity_score": 0.9412,
                "total_fields_compared": 150,
                "comparison_method": "Semantic (Intelligent Schema Mapping)",
                "start_datetime": "2025-12-11T10:30:00Z",
                "end_datetime": "2025-12-11T10:30:05Z",
                "header_validation": {
                    "acknowledgement_total": {
                        "ack_value": 8200.00,
                        "po_value": 8200.00,
                        "match": True,
                        "discrepancy_type": None
                    }
                },
                "line_items_validation": [],
                "unmatched_line_items": [],
                "all_discrepancies": [],
                "semantic_matches": []
            }
        }


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str = Field(..., description="Error type")
    details: str = Field(..., description="Error details")
    status_code: int = Field(..., description="HTTP status code")

