"""
FastAPI application entry point.

Start with: uvicorn src.api.main:app --host 127.0.0.1 --port 8000
"""

import uvicorn
from src.api.routes import app


def main():
    """Run the FastAPI application."""
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="info"
    )


if __name__ == "__main__":
    main()