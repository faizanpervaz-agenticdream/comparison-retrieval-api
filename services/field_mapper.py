#!/usr/bin/env python3
"""
Field mapping service - maps database field paths to structured validation fields.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple
import re
import json

logger = logging.getLogger(__name__)


class FieldMapper:
    """Maps database field paths to structured validation fields."""

    # Header field mappings: field_name -> (ack_paths, po_paths, field_name)
    # Updated with correct paths from user specification
    HEADER_FIELD_MAPPINGS = {
        "acknowledgement_total": (
            ["financials.totalAcknowledged", "ackInfo.acknowledgmentTotal"],  # Try both paths
            ["financials.poTotalAmount"],
            "acknowledgement_total"
        ),
        "arrival_date": (
            ["ackInfo.arrivalDate"],  # Only arrivalDate, not shipDate (they're separate fields)
            ["poInfo.expectedDeliveryDate"],
            "arrival_date"
        ),
        "dealer_ship_to_address": (
            ["dealer.dealerShipToAddress"],
            ["shipping.shipToAddress"],
            "dealer_ship_to_address"
        ),
        "po_number": (
            ["ackInfo.poNumber"],
            ["poInfo.poNumber"],
            "po_number"
        ),
        "ship_date": (
            ["ackInfo.shipDate"],
            ["poInfo.expectedDeliveryDate"],
            "ship_date"
        ),
        "ship_to": (
            ["dealer.shipToName"],
            ["shipping.shipToAddress"],  # User said "don't know" but using shipToAddress as fallback
            "ship_to"
        ),
        "vendor_name": (
            ["vendor.vendorName"],
            ["vendor.name"],
            "vendor_name"
        ),
    }
    
    # Alternative field name mappings for semantic matches (for matching field paths)
    # Be specific - avoid partial matches that could cause false positives
    HEADER_FIELD_ALTERNATIVES = {
        "dealer_ship_to_address": ["shipToAddress", "dealerShipToAddress", "endUserShipTo"],
        "vendor_name": ["vendorName", "name"],
        "po_number": ["poNumber", "systemPONumber"],
        "acknowledgement_total": ["acknowledgmentTotal", "totalAcknowledged"],
        "arrival_date": ["arrivalDate", "arrivaldate"],  # Removed "shipDate" to avoid confusion with ship_date
        "ship_date": ["shipDate", "shipdate"],  # Removed generic "ship" to avoid matching shipToAddress
    }

    # Line item field mappings: field_name -> json_path
    LINE_ITEM_FIELD_MAPPINGS = {
        "quantity": "quantity",
        "product_number": "productNumber",
        "product_desc": "productDescription",
        "option_number": "options.optionNumber",
        "option_desc": "options.optionDescription",
        "option_group": "options.optionGroup",
        "cost": "productCost",
        "total_cost": "totalPurchase",
    }

    @staticmethod
    def extract_value_from_path(data: Dict[str, Any], path: str) -> Any:
        """
        Extract value from nested dictionary using dot notation path.
        
        Args:
            data: Dictionary to extract from
            path: Dot-separated path (e.g., "ackInfo.acknowledgmentTotal")
            
        Returns:
            Extracted value or None
        """
        try:
            parts = path.split(".")
            value = data
            for part in parts:
                if isinstance(value, dict):
                    value = value.get(part)
                else:
                    return None
                if value is None:
                    return None
            return value
        except Exception:
            return None

    @staticmethod
    def parse_field_path(field_path: str) -> Tuple[Optional[str], Optional[int], Optional[str], Optional[str]]:
        """
        Parse field path to extract section, line index, product number, and field name.
        
        Examples:
            "lineItems[0].quantity" -> ("lineItems", 0, None, "quantity")
            "lineItems.PROD-STAND-1000.productDescription" -> ("lineItems", None, "PROD-STAND-1000", "productDescription")
            "lineItems.PROD-PROMO-200" -> ("lineItems", None, "PROD-PROMO-200", None)
            "ackInfo.acknowledgmentTotal" -> ("ackInfo", None, None, "acknowledgmentTotal")
            "poInfo.paymentTerms -> ackInfo.terms" -> ("ackInfo", None, None, "terms")
            
        Returns:
            Tuple of (section, line_index, product_number, field_name)
        """
        if not field_path:
            return (None, None, None, None)
        
        # Handle semantic match format: "poInfo.paymentTerms -> ackInfo.terms"
        # Use the part after the arrow (ack side) for mapping
        if " -> " in field_path:
            parts = field_path.split(" -> ")
            if len(parts) == 2:
                # Use the second part (ack side) for better matching
                field_path = parts[1].strip()
        
        # Match lineItems[index].field (array index format)
        match = re.match(r"^lineItems\[(\d+)\]\.(.+)$", field_path)
        if match:
            line_index = int(match.group(1))
            field_name = match.group(2)
            return ("lineItems", line_index, None, field_name)
        
        # Match lineItems.PRODUCT-NUMBER.field (product number as key format)
        match = re.match(r"^lineItems\.([A-Z0-9\-]+)\.(.+)$", field_path)
        if match:
            product_number = match.group(1)
            field_name = match.group(2)
            return ("lineItems", None, product_number, field_name)
        
        # Match lineItems.PRODUCT-NUMBER (entire line item)
        match = re.match(r"^lineItems\.([A-Z0-9\-]+)$", field_path)
        if match:
            product_number = match.group(1)
            return ("lineItems", None, product_number, None)
        
        # Match section.field (header fields)
        match = re.match(r"^(\w+)\.(.+)$", field_path)
        if match:
            section = match.group(1)
            field_name = match.group(2)
            return (section, None, None, field_name)
        
        # Match simple field name (no section)
        if field_path and "." not in field_path:
            return (None, None, None, field_path)
        
        return (None, None, None, None)

    def map_header_fields(
        self, discrepancies: List[Dict[str, Any]], semantic_matches: List[Dict[str, Any]],
        po_json: Optional[Dict[str, Any]] = None, ack_json: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Map header fields from discrepancies and semantic matches.
        Also extracts values directly from JSON if provided and not found in matches.
        
        Args:
            discrepancies: List of discrepancy records
            semantic_matches: List of semantic match records
            po_json: Optional PO JSON document
            ack_json: Optional ACK JSON document
        
        Returns:
            Dictionary with structured header validation fields
        """
        header_validation = {}
        
        # Process each header field mapping
        for frontend_field, (ack_paths, po_paths, _) in self.HEADER_FIELD_MAPPINGS.items():
            # Ensure paths are lists
            if isinstance(ack_paths, str):
                ack_paths = [ack_paths]
            if isinstance(po_paths, str):
                po_paths = [po_paths]
            
            # Find discrepancy or semantic match for this field
            field_data = {
                "ack_value": None,
                "po_value": None,
                "match": True,
                "discrepancy_type": None,
                "semantic_similarity": None,
            }
            
            # Extract expected field names from all paths
            all_ack_names = []
            for path in ack_paths:
                field_name = path.split(".")[-1] if "." in path else path
                all_ack_names.append(field_name)
            
            all_po_names = []
            for path in po_paths:
                field_name = path.split(".")[-1] if "." in path else path
                all_po_names.append(field_name)
            
            # Get alternative field names
            alternatives = self.HEADER_FIELD_ALTERNATIVES.get(frontend_field, [])
            all_ack_names.extend(alternatives)
            all_po_names.extend(alternatives)
            
            # Check discrepancies - look for field paths that match our expected patterns
            for disc in discrepancies:
                field_path = disc.get("field_path", "")
                section, _, _, field_name = self.parse_field_path(field_path)
                
                # Check if this matches our expected field
                if field_name:
                    field_lower = field_name.lower()
                    if any(name.lower() in field_lower for name in all_ack_names + all_po_names):
                        # Try to parse values - they might be JSON strings
                        ack_val = disc.get("poa_value")
                        po_val = disc.get("po_value")
                        
                        # Try to parse JSON if it's a string
                        if isinstance(ack_val, str):
                            try:
                                ack_val = json.loads(ack_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        if isinstance(po_val, str):
                            try:
                                po_val = json.loads(po_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        
                        field_data["ack_value"] = ack_val
                        field_data["po_value"] = po_val
                        field_data["match"] = False
                        field_data["discrepancy_type"] = disc.get("discrepancy_type")
                        field_data["semantic_similarity"] = float(disc.get("semantic_similarity")) if disc.get("semantic_similarity") else None
                        break
            
            # Check semantic matches if no discrepancy found or values are missing
            # Continue checking even if we found a discrepancy, to fill in missing values
            for match_item in semantic_matches:
                field_path = match_item.get("field_path", "")
                path_lower = field_path.lower()
                
                # Skip if we already have both values from a discrepancy
                if field_data["ack_value"] is not None and field_data["po_value"] is not None and field_data["discrepancy_type"]:
                    continue
                
                # Check if path contains our target field names or paths
                # Handle arrow format: "poInfo.paymentTerms -> ackInfo.terms" or "ackInfo.terms -> poInfo.paymentTerms"
                # Format can be either direction, so check both
                if " -> " in field_path:
                    parts = field_path.split(" -> ")
                    part1 = parts[0].strip() if len(parts) > 0 else ""
                    part2 = parts[1].strip() if len(parts) > 1 else ""
                    
                    # Try both directions: part1 could be PO or ACK, part2 could be ACK or PO
                    # Check if any of our ACK paths match either part
                    ack_matches = False
                    for ack_path in ack_paths:
                        ack_path_lower = ack_path.lower()
                        # Exact match
                        if ack_path_lower == part1.lower() or ack_path_lower == part2.lower():
                            ack_matches = True
                            break
                        # Contains match (more flexible)
                        if ack_path_lower in part1.lower() or ack_path_lower in part2.lower():
                            ack_matches = True
                            break
                        # Reverse contains (part in our path)
                        if part1.lower() in ack_path_lower or part2.lower() in ack_path_lower:
                            ack_matches = True
                            break
                        # Check field names
                        ack_field_name = ack_path.split(".")[-1] if "." in ack_path else ack_path
                        ack_field_lower = ack_field_name.lower()
                        if (ack_field_lower == part1.lower().split(".")[-1] or 
                            ack_field_lower == part2.lower().split(".")[-1] or
                            ack_field_lower in part1.lower() or ack_field_lower in part2.lower()):
                            ack_matches = True
                            break
                    
                    # Also check field names from alternatives (but be more precise)
                    if not ack_matches:
                        for name in all_ack_names:
                            name_lower = name.lower()
                            # Check if the field path ends with this field name (more precise)
                            # e.g., "ackInfo.shipDate" should match "shipDate" but not "shipToAddress"
                            if (part1.lower().endswith("." + name_lower) or part2.lower().endswith("." + name_lower) or
                                part1.lower() == name_lower or part2.lower() == name_lower):
                                ack_matches = True
                                break
                            # Also check if field name is a complete word in the path
                            # Use word boundaries to avoid partial matches
                            import re
                            pattern = r'\b' + re.escape(name_lower) + r'\b'
                            if re.search(pattern, part1.lower()) or re.search(pattern, part2.lower()):
                                ack_matches = True
                                break
                    
                    # Check if any of our PO paths match either part
                    po_matches = False
                    for po_path in po_paths:
                        po_path_lower = po_path.lower()
                        # Exact match
                        if po_path_lower == part1.lower() or po_path_lower == part2.lower():
                            po_matches = True
                            break
                        # Contains match (more flexible)
                        if po_path_lower in part1.lower() or po_path_lower in part2.lower():
                            po_matches = True
                            break
                        # Reverse contains (part in our path)
                        if part1.lower() in po_path_lower or part2.lower() in po_path_lower:
                            po_matches = True
                            break
                        # Check field names
                        po_field_name = po_path.split(".")[-1] if "." in po_path else po_path
                        po_field_lower = po_field_name.lower()
                        if (po_field_lower == part1.lower().split(".")[-1] or 
                            po_field_lower == part2.lower().split(".")[-1] or
                            po_field_lower in part1.lower() or po_field_lower in part2.lower()):
                            po_matches = True
                            break
                    
                    # Also check field names from alternatives (but be more precise)
                    if not po_matches:
                        for name in all_po_names:
                            name_lower = name.lower()
                            # Check if the field path ends with this field name (more precise)
                            part1_last = part1.lower().split(".")[-1] if "." in part1 else part1.lower()
                            part2_last = part2.lower().split(".")[-1] if "." in part2 else part2.lower()
                            if (part1_last == name_lower or part2_last == name_lower or
                                part1.lower().endswith("." + name_lower) or part2.lower().endswith("." + name_lower)):
                                po_matches = True
                                break
                            # Also check if field name is a complete word in the path (word boundary)
                            pattern = r'\b' + re.escape(name_lower) + r'\b'
                            if re.search(pattern, part1.lower()) or re.search(pattern, part2.lower()):
                                po_matches = True
                                break
                    
                    # Determine which part is ACK and which is PO based on matches
                    # If ack_matches, part1 or part2 could be ACK; same for PO
                    # We'll use poa_value for ACK and po_value for PO
                    
                    if ack_matches or po_matches:
                        ack_val = match_item.get("poa_value")
                        po_val = match_item.get("po_value")
                        
                        # Try to parse JSON if it's a string
                        if isinstance(ack_val, str):
                            try:
                                ack_val = json.loads(ack_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        if isinstance(po_val, str):
                            try:
                                po_val = json.loads(po_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        
                        # Only update if value is None (don't overwrite existing values)
                        if field_data["ack_value"] is None and ack_val is not None:
                            field_data["ack_value"] = ack_val
                        if field_data["po_value"] is None and po_val is not None:
                            field_data["po_value"] = po_val
                        
                        # Update semantic similarity and match status
                        sim_score = match_item.get("semantic_similarity")
                        if isinstance(sim_score, str):
                            try:
                                sim_score = float(sim_score)
                            except (ValueError, TypeError):
                                sim_score = None
                        elif sim_score is not None:
                            sim_score = float(sim_score)
                        if sim_score is not None:
                            field_data["semantic_similarity"] = sim_score
                        field_data["match"] = match_item.get("result") in ["EXACT_MATCH", "PASS"]
                        
                        # Break only if we have both values
                        if field_data["ack_value"] is not None and field_data["po_value"] is not None:
                            break
                    else:
                        # No arrow format - check direct match
                        # First check exact path matches
                        path_matches_ack = False
                        for ack_path in ack_paths:
                            if ack_path.lower() == path_lower or ack_path.lower() in path_lower:
                                path_matches_ack = True
                                break
                        
                        path_matches_po = False
                        for po_path in po_paths:
                            if po_path.lower() == path_lower or po_path.lower() in path_lower:
                                path_matches_po = True
                                break
                        
                        # Also check field names
                        section, _, _, field_name = self.parse_field_path(field_path)
                        field_name_matches = False
                        if field_name:
                            field_lower = field_name.lower()
                            field_name_matches = any(name.lower() in field_lower or field_lower in name.lower() for name in all_ack_names + all_po_names)
                        
                        if path_matches_ack or path_matches_po or field_name_matches:
                            ack_val = match_item.get("poa_value")
                            po_val = match_item.get("po_value")
                            
                            # Try to parse JSON if it's a string
                            if isinstance(ack_val, str):
                                try:
                                    ack_val = json.loads(ack_val)
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            if isinstance(po_val, str):
                                try:
                                    po_val = json.loads(po_val)
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            
                            # Only update if value is None (don't overwrite existing values)
                            if field_data["ack_value"] is None and ack_val is not None:
                                field_data["ack_value"] = ack_val
                            if field_data["po_value"] is None and po_val is not None:
                                field_data["po_value"] = po_val
                            
                            # Update semantic similarity and match status
                            sim_score = match_item.get("semantic_similarity")
                            if isinstance(sim_score, str):
                                try:
                                    sim_score = float(sim_score)
                                except (ValueError, TypeError):
                                    sim_score = None
                            elif sim_score is not None:
                                sim_score = float(sim_score)
                            if sim_score is not None:
                                field_data["semantic_similarity"] = sim_score
                            field_data["match"] = match_item.get("result") in ["EXACT_MATCH", "PASS"]
                            
                            # Break only if we have both values
                            if field_data["ack_value"] is not None and field_data["po_value"] is not None:
                                break
            
            # Additional explicit matching for specific field paths (for IN-118 required fields)
            # This handles cases where the field paths might not match the above logic
            # For these specific fields, we want to ensure we get the correct match even if
            # general matching already found something (to avoid cross-matching shipDate/arrivalDate)
            # So we check and override if needed
            if frontend_field in ["acknowledgement_total", "arrival_date", "ship_date"]:
                # Check for specific field path patterns
                if frontend_field == "acknowledgement_total":
                    # Look for: financials.poTotalAmount -> financials.totalAcknowledged
                    # or: financials.poTotalAmount -> ackInfo.acknowledgmentTotal
                    for match_item in semantic_matches:
                        field_path = match_item.get("field_path", "").lower()
                        if ("pototalamount" in field_path and 
                            ("totalacknowledged" in field_path or "acknowledgmenttotal" in field_path)):
                            if field_data["ack_value"] is None:
                                ack_val = match_item.get("poa_value")
                                if isinstance(ack_val, str):
                                    try:
                                        ack_val = json.loads(ack_val)
                                    except (json.JSONDecodeError, TypeError):
                                        pass
                                if ack_val is not None:
                                    field_data["ack_value"] = ack_val
                            if field_data["po_value"] is None:
                                po_val = match_item.get("po_value")
                                if isinstance(po_val, str):
                                    try:
                                        po_val = json.loads(po_val)
                                    except (json.JSONDecodeError, TypeError):
                                        pass
                                if po_val is not None:
                                    field_data["po_value"] = po_val
                            if field_data["ack_value"] is not None and field_data["po_value"] is not None:
                                sim_score = match_item.get("semantic_similarity")
                                if isinstance(sim_score, str):
                                    try:
                                        sim_score = float(sim_score)
                                    except (ValueError, TypeError):
                                        sim_score = None
                                elif sim_score is not None:
                                    sim_score = float(sim_score)
                                if sim_score is not None:
                                    field_data["semantic_similarity"] = sim_score
                                field_data["match"] = match_item.get("result") in ["EXACT_MATCH", "PASS"]
                                break
                
                elif frontend_field == "arrival_date":
                    # Look for: poInfo.expectedDeliveryDate -> ackInfo.arrivalDate
                    # IMPORTANT: Must have arrivalDate, not shipDate
                    for match_item in semantic_matches:
                        field_path = match_item.get("field_path", "").lower()
                        if ("expecteddeliverydate" in field_path and "arrivaldate" in field_path and "shipdate" not in field_path):
                            # Override any existing values to ensure correct match
                            ack_val = match_item.get("poa_value")
                            if isinstance(ack_val, str):
                                try:
                                    ack_val = json.loads(ack_val)
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            if ack_val is not None:
                                field_data["ack_value"] = ack_val
                            
                            po_val = match_item.get("po_value")
                            if isinstance(po_val, str):
                                try:
                                    po_val = json.loads(po_val)
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            if po_val is not None:
                                field_data["po_value"] = po_val
                            
                            if field_data["ack_value"] is not None and field_data["po_value"] is not None:
                                sim_score = match_item.get("semantic_similarity")
                                if isinstance(sim_score, str):
                                    try:
                                        sim_score = float(sim_score)
                                    except (ValueError, TypeError):
                                        sim_score = None
                                elif sim_score is not None:
                                    sim_score = float(sim_score)
                                if sim_score is not None:
                                    field_data["semantic_similarity"] = sim_score
                                field_data["match"] = match_item.get("result") in ["EXACT_MATCH", "PASS"]
                                break
                
                elif frontend_field == "ship_date":
                    # Look for: poInfo.expectedDeliveryDate -> ackInfo.shipDate (but not arrivalDate)
                    for match_item in semantic_matches:
                        field_path = match_item.get("field_path", "").lower()
                        if ("expecteddeliverydate" in field_path and "shipdate" in field_path and "arrivaldate" not in field_path):
                            # Override any existing values to ensure correct match
                            ack_val = match_item.get("poa_value")
                            if isinstance(ack_val, str):
                                try:
                                    ack_val = json.loads(ack_val)
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            if ack_val is not None:
                                field_data["ack_value"] = ack_val
                            
                            po_val = match_item.get("po_value")
                            if isinstance(po_val, str):
                                try:
                                    po_val = json.loads(po_val)
                                except (json.JSONDecodeError, TypeError):
                                    pass
                            if po_val is not None:
                                field_data["po_value"] = po_val
                            if field_data["ack_value"] is not None and field_data["po_value"] is not None:
                                sim_score = match_item.get("semantic_similarity")
                                if isinstance(sim_score, str):
                                    try:
                                        sim_score = float(sim_score)
                                    except (ValueError, TypeError):
                                        sim_score = None
                                elif sim_score is not None:
                                    sim_score = float(sim_score)
                                if sim_score is not None:
                                    field_data["semantic_similarity"] = sim_score
                                field_data["match"] = match_item.get("result") in ["EXACT_MATCH", "PASS"]
                                break
            
            # If still no values found and JSON is provided, extract directly from JSON
            if field_data["ack_value"] is None and ack_json:
                for ack_path in ack_paths:
                    try:
                        value = self.extract_value_from_path(ack_json, ack_path)
                        if value is not None:
                            field_data["ack_value"] = value
                            break
                    except Exception:
                        continue
            
            if field_data["po_value"] is None and po_json:
                for po_path in po_paths:
                    try:
                        value = self.extract_value_from_path(po_json, po_path)
                        if value is not None:
                            field_data["po_value"] = value
                            break
                    except Exception:
                        continue
            
            # If both values are found and match, set match to True
            if field_data["ack_value"] is not None and field_data["po_value"] is not None:
                if field_data["ack_value"] == field_data["po_value"]:
                    field_data["match"] = True
            
            header_validation[frontend_field] = field_data
        
        return header_validation
        
        return header_validation

    def _field_path_matches(self, field_path: str, db_field: str, ack_path: str, po_path: str) -> bool:
        """
        Check if a field path matches our expected patterns.
        
        Examples:
            - "ackInfo.acknowledgmentTotal" matches ack_path "ackInfo.acknowledgmentTotal"
            - "financials.poTotalAmount" matches po_path "financials.poTotalAmount"
            - "header.dealerShipToAddress -> header.shipTo" matches dealerShipToAddress
        """
        if not field_path:
            return False
        
        # Check if field path contains the target field name (case-insensitive)
        field_lower = db_field.lower()
        path_lower = field_path.lower()
        
        # Direct match on field name
        if field_lower in path_lower:
            return True
        
        # Check against ack_path and po_path
        if ack_path and ack_path.lower() in path_lower:
            return True
        if po_path and po_path.lower() in path_lower:
            return True
        
        # Handle semantic match format: "header.dealerShipToAddress -> header.shipTo"
        if " -> " in field_path:
            parts = field_path.split(" -> ")
            for part in parts:
                if field_lower in part.lower() or (ack_path and ack_path.lower() in part.lower()):
                    return True
        
        return False

    def map_line_items(
        self, discrepancies: List[Dict[str, Any]], semantic_matches: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Map line item fields from discrepancies and semantic matches.
        
        Returns:
            Tuple of (matched_line_items, unmatched_line_items)
        """
        # Group by product number (since database uses product number as key)
        # Use a dict with product_number as key, and track line_number separately
        line_items_map: Dict[str, Dict[str, Any]] = {}
        product_to_line_number: Dict[str, int] = {}
        line_counter = 1  # 1-based line numbers
        
        # Process discrepancies
        for disc in discrepancies:
            field_path = disc.get("field_path", "")
            section, line_index, product_number, field_name = self.parse_field_path(field_path)
            
            if section == "lineItems":
                # Use product_number if available, otherwise use line_index
                key = product_number if product_number else f"line_{line_index}" if line_index is not None else None
                
                if key:
                    if key not in line_items_map:
                        line_items_map[key] = {
                            "line_number": line_counter,
                            "product_number": product_number,
                            "fields": {},
                        }
                        if product_number:
                            product_to_line_number[product_number] = line_counter
                        line_counter += 1
                    
                    # Handle entire line item discrepancy (no field_name)
                    if field_name is None:
                        # This is an entire line item (e.g., EXTRA_IN_ACK)
                        # Try to parse the JSON value and extract key fields
                        ack_val = disc.get("poa_value")
                        po_val = disc.get("po_value")
                        
                        # Try to parse JSON if it's a string
                        parsed_ack_val = None
                        if isinstance(ack_val, str):
                            try:
                                parsed_ack_val = json.loads(ack_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        
                        parsed_po_val = None
                        if isinstance(po_val, str):
                            try:
                                parsed_po_val = json.loads(po_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        
                        # Extract key fields from parsed JSON if available
                        if parsed_ack_val and isinstance(parsed_ack_val, dict):
                            # Update product_number at top level if available
                            if "productNumber" in parsed_ack_val and not line_items_map[key].get("product_number"):
                                line_items_map[key]["product_number"] = parsed_ack_val.get("productNumber")
                            
                            # Extract quantity, productNumber, productDescription, etc.
                            if "quantity" in parsed_ack_val:
                                qty_field = self._map_line_item_field_name("quantity")
                                if qty_field and qty_field not in line_items_map[key]["fields"]:
                                    line_items_map[key]["fields"][qty_field] = {
                                        "ack_value": parsed_ack_val.get("quantity"),
                                        "po_value": None,
                                        "match": False,
                                        "discrepancy_type": disc.get("discrepancy_type"),
                                    }
                            
                            # Include product_number as a field validation object too
                            if "productNumber" in parsed_ack_val:
                                prod_num_field = self._map_line_item_field_name("productNumber")
                                if prod_num_field and prod_num_field not in line_items_map[key]["fields"]:
                                    line_items_map[key]["fields"][prod_num_field] = {
                                        "ack_value": parsed_ack_val.get("productNumber"),
                                        "po_value": None,
                                        "match": False,
                                        "discrepancy_type": disc.get("discrepancy_type"),
                                    }
                            
                            if "productDescription" in parsed_ack_val:
                                prod_desc_field = self._map_line_item_field_name("productDescription")
                                if prod_desc_field and prod_desc_field not in line_items_map[key]["fields"]:
                                    line_items_map[key]["fields"][prod_desc_field] = {
                                        "ack_value": parsed_ack_val.get("productDescription"),
                                        "po_value": None,
                                        "match": False,
                                        "discrepancy_type": disc.get("discrepancy_type"),
                                    }
                            
                            if "productCost" in parsed_ack_val:
                                cost_field = self._map_line_item_field_name("productCost")
                                if cost_field and cost_field not in line_items_map[key]["fields"]:
                                    line_items_map[key]["fields"][cost_field] = {
                                        "ack_value": parsed_ack_val.get("productCost"),
                                        "po_value": None,
                                        "match": False,
                                        "discrepancy_type": disc.get("discrepancy_type"),
                                    }
                            
                            if "totalPurchase" in parsed_ack_val:
                                total_cost_field = self._map_line_item_field_name("totalPurchase")
                                if total_cost_field and total_cost_field not in line_items_map[key]["fields"]:
                                    line_items_map[key]["fields"][total_cost_field] = {
                                        "ack_value": parsed_ack_val.get("totalPurchase"),
                                        "po_value": None,
                                        "match": False,
                                        "discrepancy_type": disc.get("discrepancy_type"),
                                    }
                            
                            # Extract options
                            if "options" in parsed_ack_val and isinstance(parsed_ack_val["options"], dict):
                                options = parsed_ack_val["options"]
                                if "optionNumber" in options:
                                    opt_num_field = self._map_line_item_field_name("options.optionNumber")
                                    if opt_num_field and opt_num_field not in line_items_map[key]["fields"]:
                                        line_items_map[key]["fields"][opt_num_field] = {
                                            "ack_value": options.get("optionNumber"),
                                            "po_value": None,
                                            "match": False,
                                            "discrepancy_type": disc.get("discrepancy_type"),
                                        }
                                
                                if "optionDescription" in options:
                                    opt_desc_field = self._map_line_item_field_name("options.optionDescription")
                                    if opt_desc_field and opt_desc_field not in line_items_map[key]["fields"]:
                                        line_items_map[key]["fields"][opt_desc_field] = {
                                            "ack_value": options.get("optionDescription"),
                                            "po_value": None,
                                            "match": False,
                                            "discrepancy_type": disc.get("discrepancy_type"),
                                        }
                                
                                if "optionGroup" in options:
                                    opt_group_field = self._map_line_item_field_name("options.optionGroup")
                                    if opt_group_field and opt_group_field not in line_items_map[key]["fields"]:
                                        line_items_map[key]["fields"][opt_group_field] = {
                                            "ack_value": options.get("optionGroup"),
                                            "po_value": None,
                                            "match": False,
                                            "discrepancy_type": disc.get("discrepancy_type"),
                                        }
                            
                            # Extract tags
                            if "tags" in parsed_ack_val and isinstance(parsed_ack_val["tags"], list):
                                for idx, tag in enumerate(parsed_ack_val["tags"][:5]):  # Max 5 tags
                                    tag_field = f"tag_{idx + 1}"
                                    if tag_field not in line_items_map[key]["fields"]:
                                        line_items_map[key]["fields"][tag_field] = {
                                            "ack_value": tag,
                                            "po_value": None,
                                            "match": False,
                                            "discrepancy_type": disc.get("discrepancy_type"),
                                        }
                        
                        # Store the raw discrepancy info as well
                        line_items_map[key]["fields"]["_line_item_discrepancy"] = {
                            "ack_value": parsed_ack_val if parsed_ack_val else ack_val,
                            "po_value": parsed_po_val if parsed_po_val else po_val,
                            "match": False,
                            "discrepancy_type": disc.get("discrepancy_type"),
                        }
                    else:
                        # Map field name
                        mapped_field = self._map_line_item_field_name(field_name)
                        if mapped_field:
                            if mapped_field not in line_items_map[key]["fields"]:
                                line_items_map[key]["fields"][mapped_field] = {
                                    "ack_value": None,
                                    "po_value": None,
                                    "match": True,
                                    "discrepancy_type": None,
                                }
                            
                            line_items_map[key]["fields"][mapped_field]["ack_value"] = disc.get("poa_value")
                            line_items_map[key]["fields"][mapped_field]["po_value"] = disc.get("po_value")
                            line_items_map[key]["fields"][mapped_field]["match"] = False
                            line_items_map[key]["fields"][mapped_field]["discrepancy_type"] = disc.get("discrepancy_type")
        
        # Process semantic matches
        for match in semantic_matches:
            field_path = match.get("field_path", "")
            section, line_index, product_number, field_name = self.parse_field_path(field_path)
            
            if section == "lineItems" and field_name:
                # Use product_number if available, otherwise use line_index
                key = product_number if product_number else f"line_{line_index}" if line_index is not None else None
                
                if key:
                    if key not in line_items_map:
                        line_items_map[key] = {
                            "line_number": line_counter,
                            "product_number": product_number,
                            "fields": {},
                        }
                        if product_number:
                            product_to_line_number[product_number] = line_counter
                        line_counter += 1
                    
                    mapped_field = self._map_line_item_field_name(field_name)
                    if mapped_field:
                        if mapped_field not in line_items_map[key]["fields"]:
                            line_items_map[key]["fields"][mapped_field] = {
                                "ack_value": None,
                                "po_value": None,
                                "match": True,
                                "discrepancy_type": None,
                            }
                        
                        ack_val = match.get("poa_value")
                        po_val = match.get("po_value")
                        
                        # Try to parse JSON if it's a string
                        if isinstance(ack_val, str):
                            try:
                                ack_val = json.loads(ack_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        if isinstance(po_val, str):
                            try:
                                po_val = json.loads(po_val)
                            except (json.JSONDecodeError, TypeError):
                                pass
                        
                        line_items_map[key]["fields"][mapped_field]["ack_value"] = ack_val
                        line_items_map[key]["fields"][mapped_field]["po_value"] = po_val
                        sim_score = match.get("semantic_similarity")
                        if isinstance(sim_score, str):
                            try:
                                sim_score = float(sim_score)
                            except (ValueError, TypeError):
                                sim_score = None
                        elif sim_score is not None:
                            sim_score = float(sim_score)
                        line_items_map[key]["fields"][mapped_field]["semantic_similarity"] = sim_score
                        line_items_map[key]["fields"][mapped_field]["match"] = match.get("result") in ["EXACT_MATCH", "PASS"]
        
        # Convert to list format, sorted by line_number
        matched_items = []
        unmatched_items = []
        
        # Sort by line_number
        sorted_items = sorted(line_items_map.items(), key=lambda x: x[1]["line_number"])
        
        for key, item in sorted_items:
            # Check if item has any mismatches
            has_mismatch = any(
                not field_data.get("match", True)
                for field_data in item["fields"].values()
            )
            
            # Build formatted item
            formatted_item = {
                "line_number": item["line_number"],
            }
            
            # Always add product_number at top level as identifier (if available)
            # Store it before adding fields to prevent overwriting
            top_level_product_number = None
            if item.get("product_number"):
                top_level_product_number = item["product_number"]
                formatted_item["product_number"] = top_level_product_number
            
            # Add all fields (this may include product_number as a field validation object if it was compared)
            formatted_item.update(item["fields"])
            
            # Ensure product_number remains at top level as string identifier
            # (even if it's also in fields as a validation object)
            if top_level_product_number:
                formatted_item["product_number"] = top_level_product_number
            
            if has_mismatch:
                matched_items.append(formatted_item)
            else:
                matched_items.append(formatted_item)
        
        return matched_items, unmatched_items

    def _map_line_item_field_name(self, field_name: str) -> Optional[str]:
        """
        Map database field name to frontend field name.
        
        Examples:
            "quantity" -> "qty"
            "productNumber" -> "product_number"
            "productDescription" -> "product_desc"
            "options.optionNumber" -> "option_number"
        """
        if not field_name:
            return None
            
        field_lower = field_name.lower()
        
        # Handle nested paths (e.g., "options.optionNumber")
        if "." in field_name:
            parts = field_name.split(".")
            if len(parts) == 2:
                parent, child = parts
                parent_lower = parent.lower()
                child_lower = child.lower()
                
                if parent_lower == "options":
                    if "optionnumber" in child_lower or child_lower == "optionnumber":
                        return "option_number"
                    elif "optiondescription" in child_lower or child_lower == "optiondescription":
                        return "option_desc"
                    elif "optiongroup" in child_lower or child_lower == "optiongroup":
                        return "option_group"
        
        # Direct mappings
        if field_lower == "quantity":
            return "qty"
        elif "productnumber" in field_lower or field_lower == "productnumber":
            return "product_number"
        elif "productdescription" in field_lower or field_lower == "productdescription":
            return "product_desc"
        elif "productcost" in field_lower or field_lower == "productcost":
            return "cost"
        elif "totalpurchase" in field_lower or field_lower == "totalpurchase":
            return "total_cost"
        elif "tags" in field_lower:
            # Extract tag index if present
            tag_match = re.search(r"\[(\d+)\]", field_name)
            if tag_match:
                tag_index = int(tag_match.group(1))
                return f"tag_{tag_index + 1}"  # 1-based
        
        return None

    def format_comparison_response(
        self,
        comparison_data: Dict[str, Any],
        po_json: Optional[Dict[str, Any]] = None,
        ack_json: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Format comparison data into structured response with header and line item validation.
        
        Args:
            comparison_data: Raw comparison data from database
            po_json: Optional PO JSON for extracting values
            ack_json: Optional Ack JSON for extracting values
            
        Returns:
            Formatted comparison response
        """
        discrepancies = comparison_data.get("discrepancies", [])
        semantic_matches = comparison_data.get("semantic_matches", [])
        
        # Map header fields
        header_validation = self.map_header_fields(
            discrepancies, semantic_matches, po_json=po_json, ack_json=ack_json
        )
        
        # Extract po_number from comparison_data if not found in semantic matches/discrepancies
        # po_number is stored in report_header table and should be the same for both PO and ACK
        po_number_from_data = comparison_data.get("po_number")
        if po_number_from_data and header_validation.get("po_number", {}).get("po_value") is None:
            header_validation["po_number"]["po_value"] = po_number_from_data
            header_validation["po_number"]["ack_value"] = po_number_from_data  # Usually the same
            header_validation["po_number"]["match"] = True
        
        # Note: acknowledgement_total, arrival_date, and ship_date are not in semantic matches
        # This means they weren't compared in the original comparison.
        # To populate these fields, we would need access to the original JSON documents,
        # which are not currently stored in the database.
        # These fields will remain null until they are added to the comparison process
        # or the original JSON documents are stored/accessible.
        
        # Map line items
        matched_line_items, unmatched_line_items = self.map_line_items(discrepancies, semantic_matches)
        
        # Convert semantic_similarity to numbers in semantic_matches
        formatted_semantic_matches = []
        for match in semantic_matches:
            formatted_match = match.copy()
            sim_score = match.get("semantic_similarity")
            if isinstance(sim_score, str):
                try:
                    formatted_match["semantic_similarity"] = float(sim_score)
                except (ValueError, TypeError):
                    formatted_match["semantic_similarity"] = None
            elif sim_score is not None:
                formatted_match["semantic_similarity"] = float(sim_score)
            
            # Also convert threshold to number
            threshold = match.get("threshold")
            if isinstance(threshold, str):
                try:
                    formatted_match["threshold"] = float(threshold)
                except (ValueError, TypeError):
                    pass
            elif threshold is not None:
                formatted_match["threshold"] = float(threshold)
            
            formatted_semantic_matches.append(formatted_match)
        
        # Build response
        response = {
            "report_id": comparison_data.get("report_id"),
            "po_document_id": comparison_data.get("po_number"),  # Keep as string
            "ack_document_id": comparison_data.get("ack_id"),  # Keep as string
            "tenant_id": comparison_data.get("tenant_id"),
            "status": comparison_data.get("status"),
            "similarity_score": comparison_data.get("overall_similarity_score"),
            "total_fields_compared": comparison_data.get("total_fields_compared"),
            "comparison_method": comparison_data.get("comparison_method"),
            "start_datetime": comparison_data.get("start_datetime"),
            "end_datetime": comparison_data.get("end_datetime"),
            "header_validation": header_validation,
            "line_items_validation": matched_line_items,
            "unmatched_line_items": unmatched_line_items,
            "all_discrepancies": discrepancies,
            "semantic_matches": formatted_semantic_matches,  # Use formatted version
        }
        
        return response

