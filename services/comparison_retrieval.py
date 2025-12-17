#!/usr/bin/env python3
"""
Comparison retrieval service - retrieves comparison results from database.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple
import json

import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from config import DatabaseConfig

logger = logging.getLogger(__name__)


class ComparisonRetrievalService:
    """Service for retrieving comparison results from database."""

    def __init__(self, db_config: DatabaseConfig):
        """Initialize with database configuration."""
        self.db_config = db_config

    def get_connection(self) -> psycopg2.extensions.connection:
        """Get database connection."""
        try:
            return psycopg2.connect(**self.db_config.to_dict())
        except psycopg2.OperationalError as exc:
            logger.error(f"Failed to connect to database: {exc}")
            raise

    def get_original_json_documents(
        self, ack_id: str, po_number: str, tenant_id: int
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Attempt to retrieve original PO and ACK JSON documents.
        This is a placeholder - implement based on your document storage system.
        
        Args:
            ack_id: Acknowledgment ID
            po_number: PO number
            tenant_id: Tenant identifier
            
        Returns:
            Tuple of (po_json, ack_json) or (None, None) if not available
        """
        # TODO: Implement based on your document storage system
        # This could query another table, API, or service
        # For now, return None to indicate documents are not available
        return None, None

    def get_comparison_by_ack(
        self, ack_id: str, tenant_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve comparison results by ack_id and tenant_id.
        
        Args:
            ack_id: Acknowledgment ID/number
            tenant_id: Tenant identifier
            
        Returns:
            Dictionary with comparison results or None if not found
        """
        conn = self.get_connection()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                # Get report header
                header_query = sql.SQL(
                    """
                    SELECT 
                        report_id,
                        tenant_id,
                        po_number,
                        ack_id,
                        start_datetime,
                        end_datetime,
                        status,
                        overall_similarity_score,
                        comparison_method,
                        total_fields_compared
                    FROM {schema}.{table}
                    WHERE ack_id = %s AND tenant_id = %s
                    ORDER BY start_datetime DESC
                    LIMIT 1
                    """
                ).format(
                    schema=sql.Identifier(self.db_config.schema),
                    table=sql.Identifier("report_header")
                )
                
                cursor.execute(header_query, (ack_id, tenant_id))
                header_row = cursor.fetchone()
                
                if not header_row:
                    return None
                
                report_id = header_row["report_id"]
                po_number = header_row["po_number"]
                
                # Get discrepancies
                discrepancy_query = sql.SQL(
                    """
                    SELECT 
                        discrepancy_id,
                        field_path,
                        po_value,
                        poa_value,
                        discrepancy_type,
                        semantic_similarity,
                        days_difference
                    FROM {schema}.{table}
                    WHERE report_id = %s
                    ORDER BY discrepancy_id
                    """
                ).format(
                    schema=sql.Identifier(self.db_config.schema),
                    table=sql.Identifier("report_discrepancy")
                )
                
                cursor.execute(discrepancy_query, (report_id,))
                discrepancies = [dict(row) for row in cursor.fetchall()]
                
                # Get semantic matches
                semantic_query = sql.SQL(
                    """
                    SELECT 
                        match_id,
                        field_path,
                        po_value,
                        poa_value,
                        semantic_similarity,
                        threshold,
                        result
                    FROM {schema}.{table}
                    WHERE report_id = %s
                    ORDER BY match_id
                    """
                ).format(
                    schema=sql.Identifier(self.db_config.schema),
                    table=sql.Identifier("report_semantic_match")
                )
                
                cursor.execute(semantic_query, (report_id,))
                semantic_matches = [dict(row) for row in cursor.fetchall()]
                
                # Try to get original JSON documents (if available)
                # TODO: Implement get_original_json_documents to fetch from document storage
                po_json, ack_json = self.get_original_json_documents(
                    ack_id=ack_id,
                    po_number=header_row["po_number"],
                    tenant_id=header_row["tenant_id"]
                )
                
                # Build result dictionary
                result = {
                    "report_id": report_id,
                    "tenant_id": header_row["tenant_id"],
                    "po_number": header_row["po_number"],
                    "ack_id": header_row["ack_id"],
                    "status": header_row["status"],
                    "overall_similarity_score": float(header_row["overall_similarity_score"]),
                    "total_fields_compared": header_row["total_fields_compared"],
                    "comparison_method": header_row["comparison_method"],
                    "start_datetime": header_row["start_datetime"].isoformat() if header_row["start_datetime"] else None,
                    "end_datetime": header_row["end_datetime"].isoformat() if header_row["end_datetime"] else None,
                    "discrepancies": discrepancies,
                    "semantic_matches": semantic_matches,
                    "po_json": po_json,  # Add original JSON if available
                    "ack_json": ack_json,  # Add original JSON if available
                }
                
                return result
                
        except Exception as exc:
            logger.error(f"Failed to retrieve comparison: {exc}", exc_info=True)
            raise
        finally:
            conn.close()

