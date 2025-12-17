#!/usr/bin/env python3
"""
Unit tests for ComparisonRetrievalService.
"""
from __future__ import annotations

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from services.comparison_retrieval import ComparisonRetrievalService
from config import DatabaseConfig


class TestComparisonRetrievalService:
    """Test cases for ComparisonRetrievalService."""

    def test_get_connection_success(self, mock_db_config):
        """Test successful database connection."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_connect.return_value = mock_conn
            
            service = ComparisonRetrievalService(mock_db_config)
            conn = service.get_connection()
            
            assert conn == mock_conn
            mock_connect.assert_called_once_with(**mock_db_config.to_dict())

    def test_get_connection_failure(self, mock_db_config):
        """Test database connection failure."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            import psycopg2
            mock_connect.side_effect = psycopg2.OperationalError("Connection failed")
            
            service = ComparisonRetrievalService(mock_db_config)
            
            with pytest.raises(psycopg2.OperationalError):
                service.get_connection()

    def test_get_comparison_by_ack_success(
        self, mock_db_config, sample_header_row, sample_discrepancy_rows, sample_semantic_match_rows
    ):
        """Test successful retrieval of comparison by ack_id."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            # Setup mock connection and cursor
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Setup cursor return values
            mock_cursor.fetchone.return_value = sample_header_row
            mock_cursor.fetchall.side_effect = [
                sample_discrepancy_rows,
                sample_semantic_match_rows,
            ]
            
            service = ComparisonRetrievalService(mock_db_config)
            result = service.get_comparison_by_ack("ACK-2024-1001", 1001)
            
            assert result is not None
            assert result["report_id"] == 123
            assert result["po_number"] == "PO-2024-1001"
            assert result["ack_id"] == "ACK-2024-1001"
            assert result["tenant_id"] == 1001
            assert result["status"] == "Needs User Review"
            assert result["overall_similarity_score"] == 0.9412
            assert len(result["discrepancies"]) == 2
            assert len(result["semantic_matches"]) == 1
            assert result["start_datetime"] == "2025-12-11T10:30:00"
            assert result["end_datetime"] == "2025-12-11T10:30:05"

    def test_get_comparison_by_ack_not_found(self, mock_db_config):
        """Test retrieval when comparison not found."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Return None for header (not found)
            mock_cursor.fetchone.return_value = None
            
            service = ComparisonRetrievalService(mock_db_config)
            result = service.get_comparison_by_ack("ACK-NOT-FOUND", 1001)
            
            assert result is None

    def test_get_comparison_by_ack_empty_discrepancies(self, mock_db_config, sample_header_row):
        """Test retrieval with no discrepancies."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            mock_cursor.fetchone.return_value = sample_header_row
            mock_cursor.fetchall.return_value = []  # No discrepancies or matches
            
            service = ComparisonRetrievalService(mock_db_config)
            result = service.get_comparison_by_ack("ACK-2024-1001", 1001)
            
            assert result is not None
            assert result["report_id"] == 123
            assert len(result["discrepancies"]) == 0
            assert len(result["semantic_matches"]) == 0

    def test_get_comparison_by_ack_null_datetimes(self, mock_db_config):
        """Test retrieval with null datetimes."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            from psycopg2.extras import RealDictRow
            
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Create header row with null datetimes
            header_row = RealDictRow()
            header_row["report_id"] = 123
            header_row["tenant_id"] = 1001
            header_row["po_number"] = "PO-2024-1001"
            header_row["ack_id"] = "ACK-2024-1001"
            header_row["start_datetime"] = None
            header_row["end_datetime"] = None
            header_row["status"] = "Completed"
            header_row["overall_similarity_score"] = 1.0
            header_row["comparison_method"] = "Test"
            header_row["total_fields_compared"] = 100
            
            mock_cursor.fetchone.return_value = header_row
            mock_cursor.fetchall.return_value = []
            
            service = ComparisonRetrievalService(mock_db_config)
            result = service.get_comparison_by_ack("ACK-2024-1001", 1001)
            
            assert result is not None
            assert result["start_datetime"] is None
            assert result["end_datetime"] is None

    def test_get_comparison_by_ack_database_error(self, mock_db_config):
        """Test handling of database errors."""
        with patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Simulate database error
            mock_cursor.execute.side_effect = Exception("Database error")
            
            service = ComparisonRetrievalService(mock_db_config)
            
            with pytest.raises(Exception) as exc_info:
                service.get_comparison_by_ack("ACK-2024-1001", 1001)
            
            assert "Database error" in str(exc_info.value)

