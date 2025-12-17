#!/usr/bin/env python3
"""
FastAPI application main file for IN-118 comparison retrieval.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Comparison Retrieval API (IN-118)",
    description="API for retrieving comparison results between PO and Ack",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure specific origins in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include router
app.include_router(router)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Comparison Retrieval API (IN-118)",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoint": "/api/v1/comparison/{ack_id}?tenant_id={tenant_id}",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        from config import DatabaseConfig
        from services.comparison_retrieval import ComparisonRetrievalService
        
        db_config = DatabaseConfig.from_env()
        service = ComparisonRetrievalService(db_config)
        conn = service.get_connection()
        conn.close()
        db_status = "connected"
    except Exception as exc:
        logger.warning(f"Database health check failed: {exc}")
        db_status = "disconnected"
    
    return {
        "status": "healthy",
        "database": db_status,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)  # Different port from IN-103

