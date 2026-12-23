
"""MongoDB connection management for Clinical-Trial-OS."""

import os
from functools import lru_cache

from pymongo import MongoClient
from pymongo.database import Database


MONGODB_URI = os.getenv(
    "MONGODB_URI",
    "mongodb://127.0.0.1:27017/"
)

DATABASE_NAME = os.getenv(
    "MONGODB_DATABASE",
    "clinical_trial_os"
)


@lru_cache(maxsize=1)
def get_client() -> MongoClient:
    """Create and reuse one MongoDB client."""
    return MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=5000,
    )


def get_database() -> Database:
    """Return the Clinical-Trial-OS database."""
    return get_client()[DATABASE_NAME]


def check_connection() -> bool:
    """Check whether MongoDB is reachable."""
    get_client().admin.command("ping")
    return True


def close_connection() -> None:
    """Close the MongoDB client."""
    if get_client.cache_info().currsize:
        get_client().close()
        get_client.cache_clear()
