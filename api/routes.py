#!/usr/bin/env python3
"""
API route handlers for comparison retrieval endpoints.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status

from api.models import ComparisonRetrievalResponse, ErrorResponse
from config import DatabaseConfig
from services.comparison_retrieval import ComparisonRetrievalService
from services.field_mapper import FieldMapper

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["comparison-retrieval"])

# Initialize services (lazy initialization to allow testing)
_db_config = None
_retrieval_service = None
_field_mapper = None


def get_retrieval_service() -> ComparisonRetrievalService:
    """Get or create retrieval service instance."""
    global _retrieval_service, _db_config
    if _retrieval_service is None:
        if _db_config is None:
            _db_config = DatabaseConfig.from_env()
        _retrieval_service = ComparisonRetrievalService(_db_config)
    return _retrieval_service


def get_field_mapper() -> FieldMapper:
    """Get or create field mapper instance."""
    global _field_mapper
    if _field_mapper is None:
        _field_mapper = FieldMapper()
    return _field_mapper


@router.get(
    "/comparison/{ack_id}",
    response_model=ComparisonRetrievalResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve comparison results by Ack ID",
    responses={
        404: {"model": ErrorResponse, "description": "Comparison not found"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
async def get_comparison_by_ack(
    ack_id: str,
    tenant_id: int = Query(..., description="Tenant identifier"),
) -> ComparisonRetrievalResponse:
    """
    Retrieve comparison results between PO and Ack for a given acknowledgment ID.
    
    - **ack_id**: Acknowledgment ID/number (path parameter)
    - **tenant_id**: Tenant identifier (query parameter, required)
    
    Returns structured comparison data with:
    - Header validation fields
    - Line item validation fields
    - All discrepancies
    - Semantic matches
    
    The response includes document IDs (po_number, ack_id) as strings.
    """
    try:
        logger.info(f"Retrieving comparison for ack_id={ack_id}, tenant_id={tenant_id}")
        
        # Get services
        retrieval_service = get_retrieval_service()
        field_mapper = get_field_mapper()
        
        # Retrieve comparison data from database
        comparison_data = retrieval_service.get_comparison_by_ack(ack_id, tenant_id)
        
        if not comparison_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Comparison not found for ack_id={ack_id} and tenant_id={tenant_id}",
            )
        
        # Format response with structured validation fields
        # Pass original JSON if available for extracting missing fields
        po_json = comparison_data.get("po_json")
        ack_json = comparison_data.get("ack_json")
        formatted_response = field_mapper.format_comparison_response(
            comparison_data, po_json=po_json, ack_json=ack_json
        )
        
        logger.info(
            f"Retrieved comparison: report_id={formatted_response['report_id']}, "
            f"status={formatted_response['status']}"
        )
        
        return ComparisonRetrievalResponse(**formatted_response)
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as exc:
        # Unexpected errors
        logger.error(f"Failed to retrieve comparison: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(exc)}",
        )

