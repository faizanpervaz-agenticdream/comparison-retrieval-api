#!/usr/bin/env python3
"""
Configuration management for database connections.
Copied from IN-103_Implementation for consistency.
"""
from __future__ import annotations

import os
from typing import Dict
from dataclasses import dataclass

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # python-dotenv not installed, skip loading .env file
    pass


@dataclass
class DatabaseConfig:
    """Database configuration loaded from environment variables."""
    host: str
    port: int
    user: str
    password: str
    dbname: str
    schema: str = "orderbahn_test"

    def to_dict(self) -> Dict[str, any]:
        """Convert to dictionary for psycopg2.connect()."""
        return {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
            "dbname": self.dbname,
        }

    @classmethod
    def from_env(cls) -> DatabaseConfig:
        """Load configuration from environment variables."""
        password = os.getenv("DB_PASSWORD")
        if not password:
            raise ValueError(
                "DB_PASSWORD environment variable is required. "
                "Please create a .env file with your database credentials."
            )
        
        return cls(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5433")),
            user=os.getenv("DB_USER", "orderbahn"),
            password=password,
            dbname=os.getenv("DB_NAME", "postgres"),
            schema=os.getenv("DB_SCHEMA", "orderbahn_test"),
        )

