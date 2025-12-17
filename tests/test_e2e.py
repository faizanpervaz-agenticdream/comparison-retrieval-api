#!/usr/bin/env python3
"""
End-to-end tests for IN-118 comparison retrieval API.
"""
from __future__ import annotations

import pytest
from unittest.mock import Mock, MagicMock, patch
from fastapi.testclient import TestClient
from datetime import datetime

from api.main import app
from config import DatabaseConfig
from services.comparison_retrieval import ComparisonRetrievalService
from services.field_mapper import FieldMapper


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_database_data():
    """Mock database data for E2E tests."""
    return {
        "header": {
            "report_id": 123,
            "tenant_id": 1001,
            "po_number": "PO-2024-1001",
            "ack_id": "ACK-2024-1001",
            "start_datetime": datetime(2025, 12, 11, 10, 30, 0),
            "end_datetime": datetime(2025, 12, 11, 10, 30, 5),
            "status": "Needs User Review",
            "overall_similarity_score": 0.9412,
            "comparison_method": "Semantic (Intelligent Schema Mapping)",
            "total_fields_compared": 150,
        },
        "discrepancies": [
            {
                "discrepancy_id": 1,
                "field_path": "ackInfo.acknowledgmentTotal",
                "po_value": "8200.00",
                "poa_value": "8250.00",
                "discrepancy_type": "VALUE_MISMATCH",
                "semantic_similarity": None,
                "days_difference": None,
            },
            {
                "discrepancy_id": 2,
                "field_path": "lineItems[0].quantity",
                "po_value": "10",
                "poa_value": "12",
                "discrepancy_type": "VALUE_MISMATCH",
                "semantic_similarity": None,
                "days_difference": None,
            },
            {
                "discrepancy_id": 3,
                "field_path": "lineItems[0].productCost",
                "po_value": "150.00",
                "poa_value": "155.00",
                "discrepancy_type": "VALUE_MISMATCH",
                "semantic_similarity": None,
                "days_difference": None,
            },
            {
                "discrepancy_id": 4,
                "field_path": "lineItems[1].tags[1]",
                "po_value": "office",
                "poa_value": None,
                "discrepancy_type": "MISSING_IN_ACK",
                "semantic_similarity": None,
                "days_difference": None,
            },
        ],
        "semantic_matches": [
            {
                "match_id": 1,
                "field_path": "dealer.dealerShipToAddress -> shipping.shipToAddress",
                "po_value": "123 Main Street",
                "poa_value": "123 Main St",
                "semantic_similarity": 0.95,
                "threshold": 0.75,
                "result": "PASS",
            },
            {
                "match_id": 2,
                "field_path": "vendor.vendorName -> vendor.name",
                "po_value": "Premium Office Solutions Inc.",
                "poa_value": "Premium Office Solutions Incorporated",
                "semantic_similarity": 0.92,
                "threshold": 0.75,
                "result": "PASS",
            },
        ],
    }


class TestE2E:
    """End-to-end test cases."""

    def test_full_flow_success(self, client, mock_database_data):
        """Test complete flow from API request to formatted response."""
        with patch("api.routes.get_retrieval_service") as mock_get_service, \
             patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            # Setup mock database connection
            from psycopg2.extras import RealDictRow, RealDictCursor
            
            mock_conn = MagicMock()
            mock_cursor = MagicMock(spec=RealDictCursor)
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Create RealDictRow for header
            header_row = RealDictRow()
            for key, value in mock_database_data["header"].items():
                header_row[key] = value
            
            # Create RealDictRow for discrepancies
            disc_rows = []
            for disc in mock_database_data["discrepancies"]:
                row = RealDictRow()
                for key, value in disc.items():
                    row[key] = value
                disc_rows.append(row)
            
            # Create RealDictRow for semantic matches
            match_rows = []
            for match in mock_database_data["semantic_matches"]:
                row = RealDictRow()
                for key, value in match.items():
                    row[key] = value
                match_rows.append(row)
            
            # Setup cursor return values
            mock_cursor.fetchone.return_value = header_row
            mock_cursor.fetchall.side_effect = [disc_rows, match_rows]
            
            # Create service instance and mock it
            from services.comparison_retrieval import ComparisonRetrievalService
            from config import DatabaseConfig
            mock_db_config = MagicMock(spec=DatabaseConfig)
            mock_db_config.schema = "orderbahn_test"  # Set schema as string
            service = ComparisonRetrievalService(mock_db_config)
            service.get_connection = MagicMock(return_value=mock_conn)
            mock_get_service.return_value = service
            
            # Make API request
            response = client.get("/api/v1/comparison/ACK-2024-1001?tenant_id=1001")
            
            # Verify response
            assert response.status_code == 200
            data = response.json()
            
            # Verify basic fields
            assert data["report_id"] == 123
            assert data["po_document_id"] == "PO-2024-1001"
            assert data["ack_document_id"] == "ACK-2024-1001"
            assert data["tenant_id"] == 1001
            assert data["status"] == "Needs User Review"
            assert data["similarity_score"] == 0.9412
            assert data["total_fields_compared"] == 150
            
            # Verify structured data
            assert "header_validation" in data
            assert "line_items_validation" in data
            assert "unmatched_line_items" in data
            assert "all_discrepancies" in data
            assert "semantic_matches" in data
            
            # Verify header validation has expected fields
            header_validation = data["header_validation"]
            assert "acknowledgement_total" in header_validation
            assert "dealer_ship_to_address" in header_validation
            assert "vendor_name" in header_validation
            
            # Verify discrepancies are included
            assert len(data["all_discrepancies"]) == 4
            assert len(data["semantic_matches"]) == 2
            
            # Verify line items are mapped
            assert len(data["line_items_validation"]) > 0

    def test_full_flow_not_found(self, client):
        """Test complete flow when comparison not found."""
        with patch("api.routes.get_retrieval_service") as mock_get_service, \
             patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Return None (not found)
            mock_cursor.fetchone.return_value = None
            
            # Create service instance and mock it
            from services.comparison_retrieval import ComparisonRetrievalService
            from config import DatabaseConfig
            mock_db_config = MagicMock(spec=DatabaseConfig)
            mock_db_config.schema = "orderbahn_test"  # Set schema as string
            service = ComparisonRetrievalService(mock_db_config)
            service.get_connection = MagicMock(return_value=mock_conn)
            mock_get_service.return_value = service
            
            response = client.get("/api/v1/comparison/ACK-NOT-FOUND?tenant_id=1001")
            
            assert response.status_code == 404
            data = response.json()
            assert "not found" in data["detail"].lower()

    def test_full_flow_empty_discrepancies(self, client, mock_database_data):
        """Test complete flow with no discrepancies."""
        with patch("api.routes.get_retrieval_service") as mock_get_service, \
             patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            from psycopg2.extras import RealDictRow
            
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Create header row
            header_row = RealDictRow()
            for key, value in mock_database_data["header"].items():
                header_row[key] = value
            
            mock_cursor.fetchone.return_value = header_row
            mock_cursor.fetchall.return_value = []  # No discrepancies or matches
            
            # Create service instance and mock it
            from services.comparison_retrieval import ComparisonRetrievalService
            from config import DatabaseConfig
            mock_db_config = MagicMock(spec=DatabaseConfig)
            mock_db_config.schema = "orderbahn_test"  # Set schema as string
            service = ComparisonRetrievalService(mock_db_config)
            service.get_connection = MagicMock(return_value=mock_conn)
            mock_get_service.return_value = service
            
            response = client.get("/api/v1/comparison/ACK-2024-1001?tenant_id=1001")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["all_discrepancies"]) == 0
            assert len(data["semantic_matches"]) == 0
            assert len(data["line_items_validation"]) == 0

    def test_full_flow_header_validation_mapping(self, client, mock_database_data):
        """Test that header validation fields are properly mapped."""
        with patch("api.routes.get_retrieval_service") as mock_get_service, \
             patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            from psycopg2.extras import RealDictRow
            
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Create header row
            header_row = RealDictRow()
            for key, value in mock_database_data["header"].items():
                header_row[key] = value
            
            # Create discrepancy rows
            disc_rows = []
            for disc in mock_database_data["discrepancies"]:
                row = RealDictRow()
                for key, value in disc.items():
                    row[key] = value
                disc_rows.append(row)
            
            # Create semantic match rows
            match_rows = []
            for match in mock_database_data["semantic_matches"]:
                row = RealDictRow()
                for key, value in match.items():
                    row[key] = value
                match_rows.append(row)
            
            mock_cursor.fetchone.return_value = header_row
            mock_cursor.fetchall.side_effect = [disc_rows, match_rows]
            
            # Create service instance and mock it
            from services.comparison_retrieval import ComparisonRetrievalService
            from config import DatabaseConfig
            mock_db_config = MagicMock(spec=DatabaseConfig)
            mock_db_config.schema = "orderbahn_test"  # Set schema as string
            service = ComparisonRetrievalService(mock_db_config)
            service.get_connection = MagicMock(return_value=mock_conn)
            mock_get_service.return_value = service
            
            response = client.get("/api/v1/comparison/ACK-2024-1001?tenant_id=1001")
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify header validation structure
            header_validation = data["header_validation"]
            
            # Check acknowledgement_total has discrepancy
            assert "acknowledgement_total" in header_validation
            assert header_validation["acknowledgement_total"]["match"] is False
            # Values might be parsed as numbers or kept as strings
            assert header_validation["acknowledgement_total"]["ack_value"] in ["8250.00", 8250.0, 8250.00]
            assert header_validation["acknowledgement_total"]["po_value"] in ["8200.00", 8200.0, 8200.00]
            
            # Check dealer_ship_to_address has semantic match
            assert "dealer_ship_to_address" in header_validation
            assert header_validation["dealer_ship_to_address"]["match"] is True
            assert header_validation["dealer_ship_to_address"]["semantic_similarity"] == 0.95

    def test_full_flow_line_items_mapping(self, client, mock_database_data):
        """Test that line items are properly mapped."""
        with patch("api.routes.get_retrieval_service") as mock_get_service, \
             patch("services.comparison_retrieval.psycopg2.connect") as mock_connect:
            from psycopg2.extras import RealDictRow
            
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
            mock_connect.return_value = mock_conn
            
            # Create header row
            header_row = RealDictRow()
            for key, value in mock_database_data["header"].items():
                header_row[key] = value
            
            # Create discrepancy rows
            disc_rows = []
            for disc in mock_database_data["discrepancies"]:
                row = RealDictRow()
                for key, value in disc.items():
                    row[key] = value
                disc_rows.append(row)
            
            mock_cursor.fetchone.return_value = header_row
            mock_cursor.fetchall.side_effect = [disc_rows, []]  # No semantic matches
            
            # Create service instance and mock it
            from services.comparison_retrieval import ComparisonRetrievalService
            from config import DatabaseConfig
            mock_db_config = MagicMock(spec=DatabaseConfig)
            mock_db_config.schema = "orderbahn_test"  # Set schema as string
            service = ComparisonRetrievalService(mock_db_config)
            service.get_connection = MagicMock(return_value=mock_conn)
            mock_get_service.return_value = service
            
            response = client.get("/api/v1/comparison/ACK-2024-1001?tenant_id=1001")
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify line items are mapped
            line_items = data["line_items_validation"]
            assert len(line_items) >= 1
            
            # Check first line item has quantity discrepancy
            first_item = line_items[0]
            assert first_item["line_number"] == 1  # 1-based
            assert "qty" in first_item  # Fields are directly in the item dict
            assert first_item["qty"]["match"] is False
            assert first_item["qty"]["ack_value"] == "12"
            assert first_item["qty"]["po_value"] == "10"

