#!/usr/bin/env python3
"""
Unit tests for FieldMapper.
"""
from __future__ import annotations

import pytest
from typing import Dict, Any, List

from services.field_mapper import FieldMapper


class TestFieldMapper:
    """Test cases for FieldMapper."""

    def test_extract_value_from_path_simple(self):
        """Test extracting value from simple path."""
        mapper = FieldMapper()
        data = {"ackInfo": {"acknowledgmentTotal": 8200.00}}
        
        result = mapper.extract_value_from_path(data, "ackInfo.acknowledgmentTotal")
        assert result == 8200.00

    def test_extract_value_from_path_nested(self):
        """Test extracting value from nested path."""
        mapper = FieldMapper()
        data = {
            "dealer": {
                "dealerShipToAddress": "123 Main St"
            }
        }
        
        result = mapper.extract_value_from_path(data, "dealer.dealerShipToAddress")
        assert result == "123 Main St"

    def test_extract_value_from_path_not_found(self):
        """Test extracting value when path doesn't exist."""
        mapper = FieldMapper()
        data = {"ackInfo": {"otherField": "value"}}
        
        result = mapper.extract_value_from_path(data, "ackInfo.acknowledgmentTotal")
        assert result is None

    def test_extract_value_from_path_invalid(self):
        """Test extracting value with invalid path."""
        mapper = FieldMapper()
        data = {"ackInfo": "not_a_dict"}
        
        result = mapper.extract_value_from_path(data, "ackInfo.acknowledgmentTotal")
        assert result is None

    def test_parse_field_path_line_item(self):
        """Test parsing line item field path."""
        mapper = FieldMapper()
        
        section, line_index, product_number, field_name = mapper.parse_field_path("lineItems[0].quantity")
        assert section == "lineItems"
        assert line_index == 0
        assert product_number is None
        assert field_name == "quantity"

    def test_parse_field_path_line_item_product_number(self):
        """Test parsing line item field path with product number."""
        mapper = FieldMapper()
        
        section, line_index, product_number, field_name = mapper.parse_field_path("lineItems.PROD-STAND-1000.productDescription")
        assert section == "lineItems"
        assert line_index is None
        assert product_number == "PROD-STAND-1000"
        assert field_name == "productDescription"

    def test_parse_field_path_header(self):
        """Test parsing header field path."""
        mapper = FieldMapper()
        
        section, line_index, product_number, field_name = mapper.parse_field_path("ackInfo.acknowledgmentTotal")
        assert section == "ackInfo"
        assert line_index is None
        assert product_number is None
        assert field_name == "acknowledgmentTotal"

    def test_parse_field_path_nested(self):
        """Test parsing nested field path."""
        mapper = FieldMapper()
        
        section, line_index, product_number, field_name = mapper.parse_field_path("lineItems[0].options.optionNumber")
        assert section == "lineItems"
        assert line_index == 0
        assert product_number is None
        assert field_name == "options.optionNumber"

    def test_parse_field_path_semantic_match(self):
        """Test parsing semantic match field path."""
        mapper = FieldMapper()
        
        section, line_index, product_number, field_name = mapper.parse_field_path(
            "dealer.dealerShipToAddress -> shipping.shipToAddress"
        )
        assert section == "shipping"
        assert line_index is None
        assert product_number is None
        assert field_name == "shipToAddress"  # Uses part after arrow

    def test_parse_field_path_empty(self):
        """Test parsing empty field path."""
        mapper = FieldMapper()
        
        section, line_index, product_number, field_name = mapper.parse_field_path("")
        assert section is None
        assert line_index is None
        assert product_number is None
        assert field_name is None

    def test_map_header_fields_with_discrepancies(self):
        """Test mapping header fields with discrepancies."""
        mapper = FieldMapper()
        
        discrepancies = [
            {
                "field_path": "ackInfo.acknowledgmentTotal",
                "po_value": "8200.00",
                "poa_value": "8250.00",
                "discrepancy_type": "VALUE_MISMATCH",
                "semantic_similarity": None,
            },
            {
                "field_path": "vendor.vendorName",
                "po_value": "Company Inc",
                "poa_value": "Company Inc.",
                "discrepancy_type": "VALUE_MISMATCH",
                "semantic_similarity": None,
            },
        ]
        
        semantic_matches = []
        
        result = mapper.map_header_fields(discrepancies, semantic_matches)
        
        assert "acknowledgement_total" in result
        assert result["acknowledgement_total"]["match"] is False
        # Values might be parsed as numbers or kept as strings
        assert result["acknowledgement_total"]["ack_value"] in ["8250.00", 8250.0, 8250.00]
        assert result["acknowledgement_total"]["po_value"] in ["8200.00", 8200.0, 8200.00]
        assert result["acknowledgement_total"]["discrepancy_type"] == "VALUE_MISMATCH"

    def test_map_header_fields_with_semantic_matches(self):
        """Test mapping header fields with semantic matches."""
        mapper = FieldMapper()
        
        discrepancies = []
        semantic_matches = [
            {
                "field_path": "dealer.dealerShipToAddress -> shipping.shipToAddress",
                "po_value": "123 Main Street",
                "poa_value": "123 Main St",
                "semantic_similarity": 0.95,
                "threshold": 0.75,
                "result": "PASS",
            },
        ]
        
        result = mapper.map_header_fields(discrepancies, semantic_matches)
        
        assert "dealer_ship_to_address" in result
        assert result["dealer_ship_to_address"]["match"] is True
        assert result["dealer_ship_to_address"]["semantic_similarity"] == 0.95

    def test_map_header_fields_no_matches(self):
        """Test mapping header fields with no matches."""
        mapper = FieldMapper()
        
        discrepancies = []
        semantic_matches = []
        
        result = mapper.map_header_fields(discrepancies, semantic_matches)
        
        # All fields should be present with match=True and null values
        assert "acknowledgement_total" in result
        assert result["acknowledgement_total"]["match"] is True
        assert result["acknowledgement_total"]["ack_value"] is None
        assert result["acknowledgement_total"]["po_value"] is None

    def test_map_line_items_with_discrepancies(self):
        """Test mapping line items with discrepancies."""
        mapper = FieldMapper()
        
        discrepancies = [
            {
                "field_path": "lineItems[0].quantity",
                "po_value": "10",
                "poa_value": "12",
                "discrepancy_type": "VALUE_MISMATCH",
            },
            {
                "field_path": "lineItems[0].productCost",
                "po_value": "150.00",
                "poa_value": "155.00",
                "discrepancy_type": "VALUE_MISMATCH",
            },
            {
                "field_path": "lineItems[1].quantity",
                "po_value": "5",
                "poa_value": "5",
                "discrepancy_type": "VALUE_MISMATCH",
            },
        ]
        
        semantic_matches = []
        
        matched, unmatched = mapper.map_line_items(discrepancies, semantic_matches)
        
        assert len(matched) == 2
        assert matched[0]["line_number"] == 1  # 1-based
        assert "qty" in matched[0]  # Fields are directly in the item dict
        assert matched[0]["qty"]["match"] is False
        assert matched[0]["qty"]["ack_value"] == "12"
        assert matched[0]["qty"]["po_value"] == "10"

    def test_map_line_items_with_tags(self):
        """Test mapping line items with tag discrepancies."""
        mapper = FieldMapper()
        
        discrepancies = [
            {
                "field_path": "lineItems[0].tags[1]",
                "po_value": "office",
                "poa_value": None,
                "discrepancy_type": "MISSING_IN_ACK",
            },
        ]
        
        semantic_matches = []
        
        matched, unmatched = mapper.map_line_items(discrepancies, semantic_matches)
        
        assert len(matched) == 1
        assert "tag_2" in matched[0]  # Fields are directly in the item dict
        assert matched[0]["tag_2"]["match"] is False
        assert matched[0]["tag_2"]["ack_value"] is None
        assert matched[0]["tag_2"]["po_value"] == "office"

    def test_map_line_items_empty(self):
        """Test mapping line items with no data."""
        mapper = FieldMapper()
        
        matched, unmatched = mapper.map_line_items([], [])
        
        assert len(matched) == 0
        assert len(unmatched) == 0

    def test_field_path_matches_direct(self):
        """Test field path matching - direct match."""
        mapper = FieldMapper()
        
        assert mapper._field_path_matches(
            "ackInfo.acknowledgmentTotal",
            "acknowledgmentTotal",
            "ackInfo.acknowledgmentTotal",
            "financials.poTotalAmount"
        ) is True

    def test_field_path_matches_semantic_format(self):
        """Test field path matching - semantic match format."""
        mapper = FieldMapper()
        
        assert mapper._field_path_matches(
            "dealer.dealerShipToAddress -> shipping.shipToAddress",
            "dealerShipToAddress",
            "dealer.dealerShipToAddress",
            "shipping.shipToAddress"
        ) is True

    def test_field_path_matches_case_insensitive(self):
        """Test field path matching - case insensitive."""
        mapper = FieldMapper()
        
        assert mapper._field_path_matches(
            "ACKINFO.ACKNOWLEDGMENTTOTAL",
            "acknowledgmentTotal",
            "ackInfo.acknowledgmentTotal",
            "financials.poTotalAmount"
        ) is True

    def test_format_comparison_response(self, sample_comparison_data):
        """Test formatting complete comparison response."""
        mapper = FieldMapper()
        
        result = mapper.format_comparison_response(sample_comparison_data)
        
        assert result["report_id"] == 123
        assert result["po_document_id"] == "PO-2024-1001"
        assert result["ack_document_id"] == "ACK-2024-1001"
        assert "header_validation" in result
        assert "line_items_validation" in result
        assert "unmatched_line_items" in result
        assert "all_discrepancies" in result
        assert "semantic_matches" in result
        assert len(result["all_discrepancies"]) == 4
        assert len(result["semantic_matches"]) == 2

    def test_map_header_fields_acknowledgement_total_from_semantic_match(self):
        """Test mapping acknowledgement_total from semantic match (exact match)."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "financials.poTotalAmount -> financials.totalAcknowledged",
                "po_value": "21090.0",
                "poa_value": "21090.0",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "acknowledgement_total" in result
        assert result["acknowledgement_total"]["match"] is True
        # Values might be parsed as numbers or kept as strings
        assert result["acknowledgement_total"]["ack_value"] in ["21090.0", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["po_value"] in ["21090.0", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["semantic_similarity"] == 1.0
        assert result["acknowledgement_total"]["discrepancy_type"] is None

    def test_map_header_fields_acknowledgement_total_with_acknowledgment_total_path(self):
        """Test mapping acknowledgement_total using ackInfo.acknowledgmentTotal path."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "financials.poTotalAmount -> ackInfo.acknowledgmentTotal",
                "po_value": "21090.0",
                "poa_value": "21090.0",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "acknowledgement_total" in result
        assert result["acknowledgement_total"]["match"] is True
        assert result["acknowledgement_total"]["ack_value"] in ["21090.0", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["po_value"] in ["21090.0", 21090.0, 21090.00]

    def test_map_header_fields_acknowledgement_total_mismatch(self):
        """Test mapping acknowledgement_total with value mismatch."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "financials.poTotalAmount -> financials.totalAcknowledged",
                "po_value": "21090.0",
                "poa_value": "21500.0",
                "semantic_similarity": 0.98,
                "threshold": 0.75,
                "result": "PASS",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "acknowledgement_total" in result
        assert result["acknowledgement_total"]["match"] is True  # Semantic match passed
        assert result["acknowledgement_total"]["ack_value"] in ["21500.0", 21500.0, 21500.00]
        assert result["acknowledgement_total"]["po_value"] in ["21090.0", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["semantic_similarity"] == 0.98

    def test_map_header_fields_arrival_date_from_semantic_match(self):
        """Test mapping arrival_date from semantic match."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.arrivalDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-22",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "arrival_date" in result
        assert result["arrival_date"]["match"] is True
        assert result["arrival_date"]["ack_value"] == "2024-12-22"
        assert result["arrival_date"]["po_value"] == "2024-12-20"
        assert result["arrival_date"]["semantic_similarity"] == 1.0
        assert result["arrival_date"]["discrepancy_type"] is None

    def test_map_header_fields_arrival_date_exact_match(self):
        """Test mapping arrival_date with exact date match."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.arrivalDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-20",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "arrival_date" in result
        assert result["arrival_date"]["match"] is True
        assert result["arrival_date"]["ack_value"] == "2024-12-20"
        assert result["arrival_date"]["po_value"] == "2024-12-20"

    def test_map_header_fields_ship_date_from_semantic_match(self):
        """Test mapping ship_date from semantic match."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.shipDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-20",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "ship_date" in result
        assert result["ship_date"]["match"] is True
        assert result["ship_date"]["ack_value"] == "2024-12-20"
        assert result["ship_date"]["po_value"] == "2024-12-20"
        assert result["ship_date"]["semantic_similarity"] == 1.0
        assert result["ship_date"]["discrepancy_type"] is None

    def test_map_header_fields_ship_date_different_from_arrival_date(self):
        """Test that ship_date and arrival_date are mapped separately."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.shipDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-20",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.arrivalDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-22",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        # Both should be populated separately
        assert "ship_date" in result
        assert "arrival_date" in result
        
        assert result["ship_date"]["ack_value"] == "2024-12-20"
        assert result["ship_date"]["po_value"] == "2024-12-20"
        
        assert result["arrival_date"]["ack_value"] == "2024-12-22"
        assert result["arrival_date"]["po_value"] == "2024-12-20"

    def test_map_header_fields_all_three_fields_together(self):
        """Test mapping all three fields (acknowledgement_total, arrival_date, ship_date) together."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "financials.poTotalAmount -> financials.totalAcknowledged",
                "po_value": "21090.0",
                "poa_value": "21090.0",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.arrivalDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-22",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
            {
                "field_path": "poInfo.expectedDeliveryDate -> ackInfo.shipDate",
                "po_value": "2024-12-20",
                "poa_value": "2024-12-20",
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        # Check all three fields
        assert "acknowledgement_total" in result
        assert "arrival_date" in result
        assert "ship_date" in result
        
        # Verify acknowledgement_total
        assert result["acknowledgement_total"]["ack_value"] in ["21090.0", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["po_value"] in ["21090.0", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["match"] is True
        
        # Verify arrival_date
        assert result["arrival_date"]["ack_value"] == "2024-12-22"
        assert result["arrival_date"]["po_value"] == "2024-12-20"
        assert result["arrival_date"]["match"] is True
        
        # Verify ship_date
        assert result["ship_date"]["ack_value"] == "2024-12-20"
        assert result["ship_date"]["po_value"] == "2024-12-20"
        assert result["ship_date"]["match"] is True

    def test_map_header_fields_numeric_values_as_strings(self):
        """Test that numeric values stored as strings are handled correctly."""
        mapper = FieldMapper()
        
        semantic_matches = [
            {
                "field_path": "financials.poTotalAmount -> financials.totalAcknowledged",
                "po_value": "21090.00",  # String
                "poa_value": "21090.00",  # String
                "semantic_similarity": 1.0,
                "threshold": 0.75,
                "result": "EXACT_MATCH",
            },
        ]
        
        result = mapper.map_header_fields([], semantic_matches)
        
        assert "acknowledgement_total" in result
        # Values might be parsed or kept as strings
        assert result["acknowledgement_total"]["ack_value"] in ["21090.00", 21090.0, 21090.00]
        assert result["acknowledgement_total"]["po_value"] in ["21090.00", 21090.0, 21090.00]

