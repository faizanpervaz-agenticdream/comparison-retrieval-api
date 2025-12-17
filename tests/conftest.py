#!/usr/bin/env python3
"""
Pytest configuration and fixtures for IN-118 tests.
"""
from __future__ import annotations

import pytest
from typing import Dict, Any, List
from unittest.mock import Mock, MagicMock
from datetime import datetime

from config import DatabaseConfig


@pytest.fixture
def mock_db_config():
    """Mock database configuration."""
    return DatabaseConfig(
        host="localhost",
        port=5433,
        user="test_user",
        password="test_password",
        dbname="test_db",
        schema="orderbahn_test",
    )


@pytest.fixture
def sample_comparison_data():
    """Sample comparison data from database."""
    return {
        "report_id": 123,
        "tenant_id": 1001,
        "po_number": "PO-2024-1001",
        "ack_id": "ACK-2024-1001",
        "status": "Needs User Review",
        "overall_similarity_score": 0.9412,
        "total_fields_compared": 150,
        "comparison_method": "Semantic (Intelligent Schema Mapping)",
        "start_datetime": datetime(2025, 12, 11, 10, 30, 0),
        "end_datetime": datetime(2025, 12, 11, 10, 30, 5),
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


@pytest.fixture
def sample_header_row():
    """Sample header row from database."""
    from psycopg2.extras import RealDictRow
    
    row = RealDictRow()
    row["report_id"] = 123
    row["tenant_id"] = 1001
    row["po_number"] = "PO-2024-1001"
    row["ack_id"] = "ACK-2024-1001"
    row["start_datetime"] = datetime(2025, 12, 11, 10, 30, 0)
    row["end_datetime"] = datetime(2025, 12, 11, 10, 30, 5)
    row["status"] = "Needs User Review"
    row["overall_similarity_score"] = 0.9412
    row["comparison_method"] = "Semantic (Intelligent Schema Mapping)"
    row["total_fields_compared"] = 150
    return row


@pytest.fixture
def sample_discrepancy_rows():
    """Sample discrepancy rows from database."""
    from psycopg2.extras import RealDictRow
    
    rows = []
    discrepancies = [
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
    ]
    
    for disc in discrepancies:
        row = RealDictRow()
        for key, value in disc.items():
            row[key] = value
        rows.append(row)
    
    return rows


@pytest.fixture
def sample_semantic_match_rows():
    """Sample semantic match rows from database."""
    from psycopg2.extras import RealDictRow
    
    rows = []
    matches = [
        {
            "match_id": 1,
            "field_path": "dealer.dealerShipToAddress -> shipping.shipToAddress",
            "po_value": "123 Main Street",
            "poa_value": "123 Main St",
            "semantic_similarity": 0.95,
            "threshold": 0.75,
            "result": "PASS",
        },
    ]
    
    for match in matches:
        row = RealDictRow()
        for key, value in match.items():
            row[key] = value
        rows.append(row)
    
    return rows

