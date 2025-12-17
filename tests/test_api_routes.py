#!/usr/bin/env python3
"""
Unit tests for API routes.
"""
from __future__ import annotations

import pytest
from unittest.mock import Mock, MagicMock, patch
from fastapi.testclient import TestClient

from api.main import app
from services.comparison_retrieval import ComparisonRetrievalService
from services.field_mapper import FieldMapper


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def sample_formatted_response():
    """Sample formatted comparison response."""
    return {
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
                "discrepancy_type": None,
            }
        },
        "line_items_validation": [],
        "unmatched_line_items": [],
        "all_discrepancies": [],
        "semantic_matches": [],
    }


class TestAPIRoutes:
    """Test cases for API routes."""

    def test_root_endpoint(self, client):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "IN-118" in data["message"]

    def test_health_endpoint_success(self, client):
        """Test health endpoint with successful database connection."""
        with patch("config.DatabaseConfig") as mock_config_class, \
             patch("services.comparison_retrieval.ComparisonRetrievalService") as mock_service_class:
            mock_config = MagicMock()
            mock_config_class.from_env.return_value = mock_config
            mock_service = MagicMock()
            mock_conn = MagicMock()
            mock_service.get_connection.return_value = mock_conn
            mock_service_class.return_value = mock_service
            
            response = client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert data["database"] == "connected"

    def test_health_endpoint_database_error(self, client):
        """Test health endpoint with database error."""
        with patch("config.DatabaseConfig") as mock_config_class, \
             patch("services.comparison_retrieval.ComparisonRetrievalService") as mock_service_class:
            mock_config = MagicMock()
            mock_config_class.from_env.return_value = mock_config
            mock_service = MagicMock()
            mock_service.get_connection.side_effect = Exception("Connection failed")
            mock_service_class.return_value = mock_service
            
            response = client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert data["database"] == "disconnected"

    def test_get_comparison_success(self, client, sample_formatted_response):
        """Test successful comparison retrieval."""
        with patch("api.routes.get_retrieval_service") as mock_get_retrieval, \
             patch("api.routes.get_field_mapper") as mock_get_mapper:
            
            # Mock retrieval service
            mock_retrieval = MagicMock()
            mock_comparison_data = {
                "report_id": 123,
                "po_number": "PO-2024-1001",
                "ack_id": "ACK-2024-1001",
                "discrepancies": [],
                "semantic_matches": [],
            }
            mock_retrieval.get_comparison_by_ack.return_value = mock_comparison_data
            mock_get_retrieval.return_value = mock_retrieval
            
            # Mock field mapper
            mock_mapper = MagicMock()
            mock_mapper.format_comparison_response.return_value = sample_formatted_response
            mock_get_mapper.return_value = mock_mapper
            
            response = client.get("/api/v1/comparison/ACK-2024-1001?tenant_id=1001")
            
            assert response.status_code == 200
            data = response.json()
            assert data["report_id"] == 123
            assert data["po_document_id"] == "PO-2024-1001"
            assert data["ack_document_id"] == "ACK-2024-1001"
            mock_retrieval.get_comparison_by_ack.assert_called_once_with("ACK-2024-1001", 1001)

    def test_get_comparison_not_found(self, client):
        """Test comparison not found."""
        with patch("api.routes.get_retrieval_service") as mock_get_retrieval:
            mock_retrieval = MagicMock()
            mock_retrieval.get_comparison_by_ack.return_value = None
            mock_get_retrieval.return_value = mock_retrieval
            
            response = client.get("/api/v1/comparison/ACK-NOT-FOUND?tenant_id=1001")
            
            assert response.status_code == 404
            data = response.json()
            assert "not found" in data["detail"].lower()

    def test_get_comparison_missing_tenant_id(self, client):
        """Test comparison retrieval without tenant_id."""
        response = client.get("/api/v1/comparison/ACK-2024-1001")
        
        assert response.status_code == 422  # Validation error
        data = response.json()
        assert "detail" in data

    def test_get_comparison_database_error(self, client):
        """Test handling of database errors."""
        with patch("api.routes.get_retrieval_service") as mock_get_retrieval:
            mock_retrieval = MagicMock()
            mock_retrieval.get_comparison_by_ack.side_effect = Exception("Database error")
            mock_get_retrieval.return_value = mock_retrieval
            
            response = client.get("/api/v1/comparison/ACK-2024-1001?tenant_id=1001")
            
            assert response.status_code == 500
            data = response.json()
            assert "Internal server error" in data["detail"]

    def test_get_comparison_different_ack_ids(self, client, sample_formatted_response):
        """Test retrieval with different ack_ids."""
        with patch("api.routes.get_retrieval_service") as mock_get_retrieval, \
             patch("api.routes.get_field_mapper") as mock_get_mapper:
            
            mock_retrieval = MagicMock()
            mock_comparison_data = {
                "report_id": 456,
                "po_number": "PO-2024-2002",
                "ack_id": "ACK-2024-2002",
                "discrepancies": [],
                "semantic_matches": [],
            }
            mock_retrieval.get_comparison_by_ack.return_value = mock_comparison_data
            mock_get_retrieval.return_value = mock_retrieval
            
            mock_mapper = MagicMock()
            formatted = sample_formatted_response.copy()
            formatted["report_id"] = 456
            formatted["ack_document_id"] = "ACK-2024-2002"
            mock_mapper.format_comparison_response.return_value = formatted
            mock_get_mapper.return_value = mock_mapper
            
            response = client.get("/api/v1/comparison/ACK-2024-2002?tenant_id=1001")
            
            assert response.status_code == 200
            data = response.json()
            assert data["report_id"] == 456
            assert data["ack_document_id"] == "ACK-2024-2002"
            mock_retrieval.get_comparison_by_ack.assert_called_once_with("ACK-2024-2002", 1001)

