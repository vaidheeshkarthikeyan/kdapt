from urllib.parse import quote
import os
import asyncio
import grpc
from concurrent import futures
import signal
import sys
from typing import Optional

from .services.prediction_service import PredictionServiceImpl
from .services.database import db_manager
from .config import settings
from .logger import logger
from .websocket_manager import websocket_endpoint, PredictionUpdatesBroadcaster


class PredictionServer:
    """gRPC server for prediction service"""
    
    def __init__(self):
        self.server: Optional[grpc.aio.Server] = None
        self.prediction_service = PredictionServiceImpl()
        
    async def start(self):
        """Start the gRPC server"""
        try:
            # Create gRPC server
            self.server = grpc.aio.server(
                futures.ThreadPoolExecutor(max_workers=settings.max_workers)
            )
            
            # Add prediction service
            # Note: In a real implementation, you would use the generated gRPC service
            # For now, we'll create a simple wrapper
            self.server.add_insecure_port(f"{settings.grpc_host}:{settings.grpc_port}")
            
            # Initialize database connection if configured
            if settings.database_url:
                await self._initialize_database()
            
            # Start server
            await self.server.start()
            logger.info(f"Prediction service started on {settings.grpc_host}:{settings.grpc_port}")
            
            # Setup signal handlers
            self._setup_signal_handlers()
            
            # Keep server running
            await self.server.wait_for_termination()
            
        except Exception as e:
            logger.error(f"Error starting server: {e}")
            raise
    
    async def stop(self):
        """Stop the gRPC server"""
        try:
            if self.server:
                logger.info("Shutting down prediction service...")
                await self.server.stop(grace=5.0)
                
            # Close database connections
            from .services.database import db_manager, wren_db_manager
            await db_manager.disconnect()
            await wren_db_manager.disconnect()
            
            logger.info("Prediction service shut down complete")
            
        except Exception as e:
            logger.error(f"Error stopping server: {e}")
    
    async def _initialize_database(self):
        """Initialize database connections for both prediction and Wren databases"""
        try:
            from .services.database import db_manager, wren_db_manager

            # Initialize prediction database (kdapt)
            prediction_url = settings.database_url
            if not prediction_url:
                prediction_url = f"postgresql://wrenai:{quote(os.environ['DB_PASSWORD'], safe='')}@postgres-kdapt:5432/kdapt"
                logger.info("Using default prediction database connection string")

            prediction_success = await db_manager.connect(
                prediction_url,
                "postgresql"
            )

            if not prediction_success:
                logger.warning("Failed to connect to prediction database")
            else:
                logger.info("Prediction database connection initialized successfully")

            # Initialize Wren database (karya-internal)
            wren_url = settings.effective_wren_database_url
            if not wren_url:
                wren_url = f"postgresql://wrenai:{quote(os.environ['DB_PASSWORD'], safe='')}@postgres-kdapt:5432/karya-internal"
                logger.info("Using default Wren database connection string")

            wren_success = await wren_db_manager.connect(
                wren_url,
                "postgresql"
            )

            if not wren_success:
                logger.warning("Failed to connect to Wren database")
            else:
                logger.info("Wren database connection initialized successfully")

            if not prediction_success and not wren_success:
                logger.error("Failed to connect to any database - service will use fallback mode")

        except Exception as e:
            logger.error(f"Database initialization error: {e}")
    
    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating shutdown...")
            asyncio.create_task(self.stop())
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)


# FastAPI server completely removed - using only Unified HTTP Server
# All HTTP functionality has been moved to src/unified_http_server.py


async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Wren Prediction Service")
    parser.add_argument("--mode", choices=["grpc", "http"], default="grpc",
                       help="Server mode (default: grpc)")
    parser.add_argument("--host", default=settings.grpc_host,
                       help="Server host")
    parser.add_argument("--port", type=int,
                       help="Server port")
    
    args = parser.parse_args()
    
    # Override settings with command line arguments
    if args.host:
        settings.grpc_host = args.host
        settings.fastapi_host = args.host
    
    if args.port:
        if args.mode == "grpc":
            settings.grpc_port = args.port
        else:
            settings.fastapi_port = args.port
    
    try:
        if args.mode == "grpc":
            server = PredictionServer()
            await server.start()
        elif args.mode == "http":
            # Use ONLY the new Unified HTTP Server - NO FastAPI
            logger.info("🚀 Starting Unified KDAPT HTTP Server (FastAPI completely disabled)")
            from .simple_session_server import UnifiedKDAPTServer
            server = UnifiedKDAPTServer(
                host=settings.fastapi_host,
                port=settings.fastapi_port
            )
            # Start server in sync mode (it runs its own thread internally)
            server.start()

            # Keep main thread alive
            try:
                import signal
                import time

                def signal_handler(signum, frame):
                    logger.info(f"🛑 Received signal {signum}, shutting down unified server...")
                    server.stop()
                    sys.exit(0)

                signal.signal(signal.SIGINT, signal_handler)
                signal.signal(signal.SIGTERM, signal_handler)

                logger.info("✅ Unified KDAPT server is running...")
                logger.info("🌐 Visit http://localhost:8001/health to test")

                # Keep main thread alive
                while True:
                    time.sleep(1)

            except KeyboardInterrupt:
                logger.info("🛑 Shutting down unified server...")
                server.stop()
        else:
            logger.error("Invalid server mode or HTTP server not available")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")
    except Exception as e:
        logger.error(f"Server error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())