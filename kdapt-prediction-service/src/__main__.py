"""
Main entry point for the Wren Prediction Service
"""

import asyncio
from .server import main

if __name__ == "__main__":
    asyncio.run(main())