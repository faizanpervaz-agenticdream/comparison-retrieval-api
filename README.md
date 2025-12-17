# IN-118: Comparison Retrieval API

**Retrieve comparison results between Purchase Orders (PO) and Acknowledgments (Ack) for display in the Ack detail view.**

## Overview

This FastAPI microservice provides a REST API endpoint to retrieve and format comparison results from the database. It transforms raw comparison data into structured validation fields suitable for frontend display.

## Features

- ✅ Retrieve comparison results by `ack_id` and `tenant_id`
- ✅ Structured header validation fields (acknowledgement_total, arrival_date, ship_date, etc.)
- ✅ Structured line item validation fields (qty, product_desc, cost, tags, etc.)
- ✅ Document IDs (po_number, ack_id) included as strings
- ✅ Comprehensive response with all discrepancies and semantic matches
- ✅ GraphQL-compatible response format

## API Documentation

### Base URL
```
http://localhost:8001
```

### Interactive API Docs
- **Swagger UI**: http://localhost:8001/docs
- **ReDoc**: http://localhost:8001/redoc

### Endpoints

#### GET `/api/v1/comparison/{ack_id}`
Retrieve comparison results for a specific acknowledgment.

**Path Parameters:**
- `ack_id` (string): Acknowledgment ID/number

**Query Parameters:**
- `tenant_id` (integer, required): Tenant identifier

**Response:**
```json
{
  "report_id": 10,
  "po_document_id": "PO-2024-1003",
  "ack_document_id": "ACK-2024-1003",
  "tenant_id": 1001,
  "status": "Needs User Review",
  "header_validation": { ... },
  "line_items_validation": [ ... ],
  "all_discrepancies": [ ... ],
  "semantic_matches": [ ... ]
}
```

**Status Codes:**
- `200 OK`: Comparison found and returned
- `404 Not Found`: Comparison not found for given ack_id and tenant_id
- `500 Internal Server Error`: Server error

#### GET `/health`
Health check endpoint for monitoring and load balancers.

**Response:**
```json
{
  "status": "healthy",
  "database": "connected"
}
```

## Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL database with `orderbahn_test` schema
- Access to `report_header`, `report_discrepancy`, and `report_semantic_match` tables

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd IN-118_Implementation
   ```

2. **Create virtual environment (recommended):**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```bash
   cp env.example .env
   # Edit .env and fill in your database credentials
   ```

5. **Run the API:**
   ```bash
   python -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
   ```

6. **Verify it's working:**
   ```bash
   curl http://localhost:8001/health
   ```

### Development

**Run with auto-reload:**
```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
```

**Run tests:**
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=api --cov=services --cov=config --cov-report=html

# Run specific test file
pytest tests/test_field_mapper.py -v
```

**Code quality checks:**
```bash
# Format code
black api services config.py tests

# Lint code
flake8 api services config.py

# Type checking (if using mypy)
mypy api services
```

## Project Structure

```
IN-118_Implementation/
├── api/                    # FastAPI application
│   ├── main.py            # Application entry point
│   ├── models.py          # Pydantic models for requests/responses
│   └── routes.py          # API route handlers
├── services/              # Business logic
│   ├── comparison_retrieval.py  # Database retrieval service
│   └── field_mapper.py          # Field mapping and formatting
├── tests/                 # Test suite
│   ├── conftest.py        # Pytest fixtures
│   ├── test_api_routes.py
│   ├── test_comparison_retrieval.py
│   ├── test_e2e.py
│   └── test_field_mapper.py
├── config.py             # Configuration management
├── requirements.txt       # Python dependencies
├── pytest.ini            # Pytest configuration
├── pyproject.toml        # Black, pytest, coverage config
├── .flake8               # Flake8 linting config
├── .env.example          # Environment variables template
├── Dockerfile            # Container definition
├── .dockerignore         # Docker ignore patterns
└── README.md             # This file
```

## Database Schema

Uses existing tables in `orderbahn_test` schema:
- `report_header`: Comparison report metadata
- `report_discrepancy`: Field-level discrepancies
- `report_semantic_match`: Semantic matches between PO and Ack fields

## Testing

### Test Coverage
- **Target**: 70-90% coverage
- **Current**: ~68% (see coverage report)

### Running Tests

```bash
# All tests
pytest

# With coverage report
pytest --cov=api --cov=services --cov=config --cov-report=term-missing

# Specific test categories
pytest -m unit          # Unit tests only
pytest -m integration    # Integration tests only
pytest -m e2e           # End-to-end tests only
```

### Test Structure
- **Unit tests**: Test individual functions/components in isolation
- **Integration tests**: Test service interactions with database
- **E2E tests**: Test complete API request/response flow

## Environment Variables

See `env.example` for all available configuration options.

**Required:**
- `DB_PASSWORD`: Database password

**Optional (with defaults):**
- `DB_HOST`: Database host (default: localhost)
- `DB_PORT`: Database port (default: 5433)
- `DB_USER`: Database user (default: orderbahn)
- `DB_NAME`: Database name (default: postgres)
- `DB_SCHEMA`: Database schema (default: orderbahn_test)

## Docker

### Build Image
```bash
docker build -t in-118-comparison-retrieval:latest .
```

### Run Container
```bash
docker run -p 8001:8001 \
  -e DB_HOST=host.docker.internal \
  -e DB_PASSWORD=your_password \
  in-118-comparison-retrieval:latest
```

### Docker Compose (if needed)
```yaml
version: '3.8'
services:
  api:
    build: .
    ports:
      - "8001:8001"
    environment:
      - DB_HOST=postgres
      - DB_PASSWORD=${DB_PASSWORD}
    depends_on:
      - postgres
```

## CI/CD

GitHub Actions workflow (`.github/workflows/ci.yml`) automatically:
- Runs linting (Flake8)
- Checks code formatting (Black)
- Runs test suite with coverage
- Builds Docker image (on main branch)

## Implementation Decisions

Based on requirements analysis:

1. **Document IDs**: Kept as strings (as specified)
2. **Ship To**: Uses `dealer.dealerShipToAddress` (Ack) vs `shipping.shipToAddress` (PO)
3. **Line Numbers**: 1-based (user-friendly)
4. **Line Item Ship Date**: Uses header-level `ackInfo.shipDate` for all items
5. **Total Cost**: Uses `totalPurchase` (after discounts)
6. **Response Scope**: Comprehensive (all data + structured validation)
7. **Line Item Matching**: Matched items + unmatched separately
8. **Missing Fields**: Included with `null` values
9. **Currency**: Numbers (easier to work with)
10. **Dates**: ISO 8601 strings
11. **Ship To Object**: String comparison

## Error Handling

- **404 Not Found**: Comparison not found for given ack_id and tenant_id
- **500 Internal Server Error**: Database errors, unexpected exceptions
- All errors return standardized JSON format:
  ```json
  {
    "detail": "Error message"
  }
  ```

## Logging

Structured logging with timestamps, log levels, and context:
- **INFO**: Normal operations, API requests
- **WARNING**: Non-critical issues (e.g., database connection warnings)
- **ERROR**: Errors that need attention

## Security

- Input validation via Pydantic models
- SQL injection prevention via parameterized queries (psycopg2)
- Environment variables for sensitive data
- No hardcoded credentials

## Performance

- Efficient database queries with proper indexing
- Connection pooling via psycopg2
- Minimal data transformation overhead

## Integration

This service can be:
- Integrated with existing IN-103_Implementation FastAPI app
- Run as standalone microservice
- Integrated with GraphQL gateway
- Deployed independently

## Contributing

1. Create feature branch: `git checkout -b feature/your-feature`
2. Make changes and add tests
3. Run tests and linting: `pytest && flake8 && black --check`
4. Commit with conventional commits format
5. Create pull request

## License

[Add your license here]

## Support

For issues or questions, please contact the development team.

