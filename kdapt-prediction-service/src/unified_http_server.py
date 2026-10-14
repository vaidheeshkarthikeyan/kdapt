#!/usr/bin/env python3
"""
Unified HTTP server for KDAPT Prediction Service
Replaces FastAPI with a simple, well-structured HTTP router
Handles all API endpoints: sessions, questions, predictions, uploads, intelligence
"""

import json
import asyncio
import threading
import io
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from typing import Dict, Any, Optional
import traceback
from pathlib import Path

from .services.session_manager import session_manager
from .logger import logger
from .config import settings


class UnifiedHTTPHandler(BaseHTTPRequestHandler):
    """Unified HTTP handler for all prediction service endpoints"""

    def _set_headers(self, status_code: int = 200, content_type: str = "application/json"):
        """Set standard HTTP headers"""
        self.send_response(status_code)
        self.send_header('Content-Type', content_type)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def _send_json_response(self, data: Dict[Any, Any], status_code: int = 200):
        """Send JSON response"""
        self._set_headers(status_code)
        response = json.dumps(data, indent=2, default=str)
        self.wfile.write(response.encode('utf-8'))

    def _send_error_response(self, message: str, status_code: int = 500):
        """Send error response"""
        self._send_json_response({
            "success": False,
            "error": message,
            "status_code": status_code
        }, status_code)

    def _send_file_response(self, file_path: Path, content_type: str = None):
        """Send file response"""
        try:
            if not file_path.exists():
                self._send_error_response("File not found", 404)
                return

            if content_type is None:
                if file_path.suffix == '.html':
                    content_type = 'text/html'
                elif file_path.suffix == '.css':
                    content_type = 'text/css'
                elif file_path.suffix == '.js':
                    content_type = 'application/javascript'
                elif file_path.suffix in ['.png', '.jpg', '.jpeg']:
                    content_type = 'image/*'
                else:
                    content_type = 'application/octet-stream'

            self._set_headers(200, content_type)
            with open(file_path, 'rb') as f:
                self.wfile.write(f.read())
        except Exception as e:
            logger.error(f"Error serving file {file_path}: {e}")
            self._send_error_response("Failed to serve file", 500)

    def _parse_path_and_query(self):
        """Parse URL path and query parameters"""
        parsed = urlparse(self.path)
        path_parts = [part for part in parsed.path.split('/') if part]
        query_params = parse_qs(parsed.query)

        # Convert single-item lists to values
        for key, value in query_params.items():
            if len(value) == 1:
                query_params[key] = value[0]

        return path_parts, query_params

    def _get_request_body(self) -> Dict[Any, Any]:
        """Get and parse request body"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length > 0:
                body = self.rfile.read(content_length).decode('utf-8')
                return json.loads(body) if body else {}
            return {}
        except Exception as e:
            logger.error(f"Error parsing request body: {e}")
            return {}

    def _run_async(self, coro):
        """Run async function in sync context"""
        try:
            # Get or create event loop for this thread
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            if loop.is_running():
                # If loop is already running, use thread executor
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, coro)
                    return future.result()
            else:
                return loop.run_until_complete(coro)
        except Exception as e:
            logger.error(f"Error running async function: {e}")
            raise

    def do_OPTIONS(self):
        """Handle CORS preflight requests"""
        self._set_headers(200)

    def do_GET(self):
        """Handle GET requests"""
        try:
            path_parts, query_params = self._parse_path_and_query()

            # ============================================================================
            # HEALTH CHECK ENDPOINTS
            # ============================================================================
            if path_parts == ['health']:
                self._handle_health_check()

            # ============================================================================
            # SESSION MANAGEMENT ENDPOINTS
            # ============================================================================
            elif path_parts == ['api', 'sessions']:
                self._handle_list_sessions(query_params)

            elif len(path_parts) == 3 and path_parts[:2] == ['api', 'sessions']:
                session_id = path_parts[2]
                if session_id == 'test':
                    self._handle_test_session()
                else:
                    self._handle_get_session(session_id)

            elif len(path_parts) == 4 and path_parts[:3] == ['api', 'sessions'] and path_parts[3] == 'data':
                session_id = path_parts[2]
                self._handle_get_session_data(session_id, query_params)

            # ============================================================================
            # QUESTIONS MANAGEMENT ENDPOINTS
            # ============================================================================
            elif path_parts == ['api', 'questions', 'original']:
                self._handle_get_original_questions(query_params)

            elif path_parts == ['api', 'questions', 'ready']:
                self._handle_get_ready_questions(query_params)

            elif path_parts == ['api', 'questions', 'preprocessed']:
                self._handle_get_preprocessed_questions(query_params)

            elif len(path_parts) == 3 and path_parts[:2] == ['api', 'questions']:
                question_id = path_parts[2]
                try:
                    question_id = int(question_id)
                    self._handle_get_question_details(question_id)
                except ValueError:
                    self._send_error_response("Invalid question ID", 400)

            # ============================================================================
            # PREDICTION ENDPOINTS
            # ============================================================================
            elif len(path_parts) == 3 and path_parts[:2] == ['api', 'predictions']:
                session_id = path_parts[2]
                self._handle_get_prediction_status(session_id)

            # ============================================================================
            # MODEL & INTELLIGENCE ENDPOINTS
            # ============================================================================
            elif path_parts == ['models']:
                self._handle_get_available_models()

            elif path_parts == ['api', 'intelligence', 'opportunities']:
                self._handle_get_intelligence_opportunities(query_params)

            elif path_parts == ['debug', 'sessions']:
                self._handle_debug_sessions()

            # ============================================================================
            # UI STATIC FILE SERVING
            # ============================================================================
            elif self._serve_ui_files(path_parts):
                pass  # Handled by _serve_ui_files

            else:
                self._send_error_response("Endpoint not found", 404)

        except Exception as e:
            logger.error(f"Error in GET handler: {e}")
            logger.error(traceback.format_exc())
            self._send_error_response(f"Internal server error: {str(e)}", 500)

    def do_POST(self):
        """Handle POST requests"""
        try:
            path_parts, query_params = self._parse_path_and_query()
            body = self._get_request_body()

            # ============================================================================
            # SESSION MANAGEMENT
            # ============================================================================
            if path_parts == ['api', 'sessions', 'test']:
                self._handle_test_session()

            elif path_parts == ['api', 'sessions']:
                self._handle_create_session(body)

            # ============================================================================
            # QUESTION ANALYSIS
            # ============================================================================
            elif path_parts == ['api', 'questions', 'analyze']:
                self._handle_analyze_questions(body)

            elif path_parts == ['api', 'questions', 'sample']:
                self._handle_sample_questions(body)

            elif len(path_parts) == 4 and path_parts[:3] == ['api', 'questions'] and path_parts[3] == 'predict':
                question_id = path_parts[2]
                try:
                    question_id = int(question_id)
                    self._handle_create_prediction_from_question(question_id, body)
                except ValueError:
                    self._send_error_response("Invalid question ID", 400)

            # ============================================================================
            # FILE UPLOAD & DATASET MANAGEMENT
            # ============================================================================
            elif path_parts == ['api', 'upload']:
                self._handle_file_upload()

            elif len(path_parts) == 4 and path_parts[:3] == ['api', 'dataset'] and path_parts[3] == 'analyze':
                session_id = path_parts[2]
                self._handle_analyze_dataset(session_id, body)

            elif len(path_parts) == 4 and path_parts[:3] == ['api', 'dataset'] and path_parts[3] == 'predict':
                session_id = path_parts[2]
                self._handle_predict_from_dataset(session_id, body)

            # ============================================================================
            # PREDICTION EXECUTION
            # ============================================================================
            elif len(path_parts) == 4 and path_parts[:3] == ['api', 'predictions'] and path_parts[3] == 'execute':
                session_id = path_parts[2]
                self._handle_execute_prediction(session_id, body)

            # ============================================================================
            # INTELLIGENCE & MONITORING
            # ============================================================================
            elif path_parts == ['api', 'intelligence', 'sync']:
                self._handle_sync_wren_questions()

            else:
                self._send_error_response("POST endpoint not found", 404)

        except Exception as e:
            logger.error(f"Error in POST handler: {e}")
            logger.error(traceback.format_exc())
            self._send_error_response(f"Internal server error: {str(e)}", 500)

    def do_PUT(self):
        """Handle PUT requests"""
        try:
            path_parts, query_params = self._parse_path_and_query()
            body = self._get_request_body()

            if len(path_parts) == 3 and path_parts[:2] == ['api', 'sessions']:
                session_id = path_parts[2]
                self._handle_update_session(session_id, body)
            else:
                self._send_error_response("PUT endpoint not found", 404)

        except Exception as e:
            logger.error(f"Error in PUT handler: {e}")
            logger.error(traceback.format_exc())
            self._send_error_response(f"Internal server error: {str(e)}", 500)

    def do_DELETE(self):
        """Handle DELETE requests"""
        try:
            path_parts, query_params = self._parse_path_and_query()

            if len(path_parts) == 3 and path_parts[:2] == ['api', 'sessions']:
                session_id = path_parts[2]
                self._handle_delete_session(session_id)
            else:
                self._send_error_response("DELETE endpoint not found", 404)

        except Exception as e:
            logger.error(f"Error in DELETE handler: {e}")
            logger.error(traceback.format_exc())
            self._send_error_response(f"Internal server error: {str(e)}", 500)

    # ============================================================================
    # UI FILE SERVING METHODS
    # ============================================================================

    def _serve_ui_files(self, path_parts) -> bool:
        """Serve UI static files - returns True if handled"""
        ui_build_path = Path(__file__).parent.parent / "ui" / "build"

        if not ui_build_path.exists():
            return False

        # Serve root page
        if not path_parts:
            self._send_file_response(ui_build_path / "index.html")
            return True

        # Serve specific UI pages
        if len(path_parts) == 1 and path_parts[0] in ['dashboard', 'questions', 'sessions', 'upload']:
            self._send_file_response(ui_build_path / "index.html")
            return True

        # Serve static assets
        if path_parts and path_parts[0] == 'static':
            asset_path = ui_build_path
            for part in path_parts:
                asset_path = asset_path / part
            if asset_path.exists() and asset_path.is_file():
                self._send_file_response(asset_path)
                return True

        # Serve other assets (favicon, manifest, etc.)
        if len(path_parts) == 1:
            asset_path = ui_build_path / path_parts[0]
            if asset_path.exists() and asset_path.is_file():
                self._send_file_response(asset_path)
                return True

        return False

    # ============================================================================
    # HEALTH & DEBUG METHODS
    # ============================================================================

    def _handle_health_check(self):
        """Handle health check endpoint"""
        self._send_json_response({
            "status": "healthy",
            "version": "1.0.0",
            "server": "Unified HTTP Server",
            "endpoints": {
                "sessions": ["GET /api/sessions", "POST /api/sessions", "GET /api/sessions/{id}"],
                "questions": ["GET /api/questions/ready", "POST /api/questions/analyze", "GET /api/questions/{id}"],
                "predictions": ["GET /api/predictions/{session_id}", "POST /api/predictions/{session_id}/execute"],
                "upload": ["POST /api/upload"],
                "models": ["GET /models"],
                "intelligence": ["GET /api/intelligence/opportunities"]
            }
        })

    def _handle_debug_sessions(self):
        """Handle debug sessions endpoint"""
        try:
            result = self._run_async(session_manager.list_sessions())
            self._send_json_response({
                "success": True,
                "session_count": len(result),
                "debug_message": "Session manager is working",
                "sessions": result
            })
        except Exception as e:
            logger.error(f"Error in debug sessions: {e}")
            self._send_error_response(f"Failed to get debug info: {str(e)}", 500)

    # ============================================================================
    # SESSION MANAGEMENT METHODS (Working - from existing code)
    # ============================================================================

    def _handle_list_sessions(self, query_params):
        """Handle GET /api/sessions"""
        try:
            limit = int(query_params.get('limit', 50))
            offset = int(query_params.get('offset', 0))
            session_type = query_params.get('session_type', None)
            search = query_params.get('search', None)

            result = self._run_async(session_manager.list_sessions())

            self._send_json_response({
                "success": True,
                "data": result,
                "count": len(result),
                "query": {
                    "limit": limit,
                    "offset": offset,
                    "session_type": session_type,
                    "search": search
                }
            })
        except Exception as e:
            logger.error(f"Error listing sessions: {e}")
            self._send_error_response(f"Failed to list sessions: {str(e)}", 500)

    def _handle_get_session(self, session_id):
        """Handle GET /api/sessions/{session_id}"""
        try:
            result = self._run_async(session_manager.get_session(session_id))
            if result:
                self._send_json_response({
                    "success": True,
                    "data": result
                })
            else:
                self._send_error_response("Session not found", 404)
        except Exception as e:
            logger.error(f"Error getting session {session_id}: {e}")
            self._send_error_response(f"Failed to get session: {str(e)}", 500)

    def _handle_get_session_data(self, session_id, query_params):
        """Handle GET /api/sessions/{session_id}/data"""
        try:
            page = int(query_params.get('page', 0))
            page_size = int(query_params.get('page_size', 50))

            # This would need to be implemented in session_manager
            self._send_json_response({
                "success": True,
                "data": {
                    "rows": [],
                    "total_rows": 0,
                    "page": page,
                    "page_size": page_size,
                    "has_more": False
                },
                "message": "Session data preview not implemented yet"
            })
        except Exception as e:
            logger.error(f"Error getting session data {session_id}: {e}")
            self._send_error_response(f"Failed to get session data: {str(e)}", 500)

    def _handle_test_session(self):
        """Handle session test endpoint"""
        try:
            test_result = self._run_async(session_manager.create_session({
                "session_name": f"test_session_{uuid.uuid4().hex[:8]}",
                "session_type": "test",
                "status": "ready"
            }))
            self._send_json_response({
                "success": True,
                "message": "Session test successful",
                "test_session": test_result
            })
        except Exception as e:
            logger.error(f"Error in session test: {e}")
            self._send_error_response(f"Session test failed: {str(e)}", 500)

    def _handle_create_session(self, body):
        """Handle POST /api/sessions"""
        try:
            # Auto-fetch asking_task_id if not provided but thread_response_id is
            asking_task_id = body.get('source_asking_task_id')
            thread_response_id = body.get('source_thread_response_id')

            logger.info(f"🔧 DEBUG: Body received: asking_task_id={asking_task_id}, thread_response_id={thread_response_id}")
            logger.info(f"🔧 DEBUG: Condition check: not asking_task_id={not asking_task_id}, thread_response_id={bool(thread_response_id)}")

            if not asking_task_id and thread_response_id:
                logger.info(f"🔍 Auto-fetching asking_task_id for thread_response {thread_response_id}")
                try:
                    from .services.database import wren_db_manager
                    logger.info(f"🔧 DEBUG: wren_db_manager imported: {wren_db_manager is not None}")
                    if wren_db_manager.engine:
                        logger.info("🔧 DEBUG: wren_db_manager.engine exists")
                        from sqlalchemy import text
                        with wren_db_manager.engine.connect() as conn:
                            query = text("SELECT asking_task_id FROM thread_response WHERE id = :id")
                            result_row = conn.execute(query, {'id': thread_response_id})
                            row = result_row.fetchone()
                            if row:
                                body['source_asking_task_id'] = row[0]
                                logger.info(f"✅ Auto-fetched asking_task_id: {row[0]} for thread_response {thread_response_id}")
                            else:
                                logger.warning(f"⚠️ No thread_response found with id {thread_response_id}")
                    else:
                        logger.error("❌ wren_db_manager.engine is None")
                except Exception as e:
                    logger.error(f"❌ Error auto-fetching asking_task_id: {e}")
                    import traceback
                    logger.error(f"❌ Full traceback: {traceback.format_exc()}")
            else:
                logger.info(f"🔧 DEBUG: Skipping auto-fetch - condition not met")

            result = self._run_async(session_manager.create_session(body))
            self._send_json_response({
                "success": True,
                "data": result,
                "message": "Session created successfully"
            }, 201)
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            self._send_error_response(f"Failed to create session: {str(e)}", 500)

    def _handle_update_session(self, session_id, body):
        """Handle PUT /api/sessions/{session_id}"""
        try:
            result = self._run_async(session_manager.update_session(session_id, body))
            if result:
                self._send_json_response({
                    "success": True,
                    "data": result,
                    "message": "Session updated successfully"
                })
            else:
                self._send_error_response("Session not found", 404)
        except Exception as e:
            logger.error(f"Error updating session {session_id}: {e}")
            self._send_error_response(f"Failed to update session: {str(e)}", 500)

    def _handle_delete_session(self, session_id):
        """Handle DELETE /api/sessions/{session_id}"""
        try:
            result = self._run_async(session_manager.delete_session(session_id))
            if result:
                self._send_json_response({
                    "success": True,
                    "message": "Session deleted successfully"
                })
            else:
                self._send_error_response("Session not found", 404)
        except Exception as e:
            logger.error(f"Error deleting session {session_id}: {e}")
            self._send_error_response(f"Failed to delete session: {str(e)}", 500)

    # ============================================================================
    # PLACEHOLDER METHODS FOR REMAINING ENDPOINTS
    # These will be implemented in subsequent steps
    # ============================================================================

    def _handle_get_original_questions(self, query_params):
        """Handle GET /api/questions/original"""
        self._send_json_response({
            "success": True,
            "data": [],
            "message": "Original questions endpoint - implementation pending"
        })

    def _handle_get_ready_questions(self, query_params):
        """Handle GET /api/questions/ready"""
        self._send_json_response({
            "success": True,
            "data": [],
            "message": "Ready questions endpoint - implementation pending"
        })

    def _handle_get_preprocessed_questions(self, query_params):
        """Handle GET /api/questions/preprocessed"""
        self._send_json_response({
            "success": True,
            "data": [],
            "message": "Preprocessed questions endpoint - implementation pending"
        })

    def _handle_get_question_details(self, question_id):
        """Handle GET /api/questions/{question_id}"""
        self._send_json_response({
            "success": True,
            "data": {"id": question_id},
            "message": "Question details endpoint - implementation pending"
        })

    def _handle_analyze_questions(self, body):
        """Handle POST /api/questions/analyze"""
        self._send_json_response({
            "success": True,
            "data": {"analyzed": 0},
            "message": "Question analysis endpoint - implementation pending"
        })

    def _handle_sample_questions(self, body):
        """Handle POST /api/questions/sample"""
        self._send_json_response({
            "success": True,
            "data": [],
            "message": "Sample questions endpoint - implementation pending"
        })

    def _handle_create_prediction_from_question(self, question_id, body):
        """Handle POST /api/questions/{question_id}/predict"""
        self._send_json_response({
            "success": True,
            "data": {"session_id": f"session_{uuid.uuid4().hex[:8]}"},
            "message": "Prediction from question endpoint - implementation pending"
        })

    def _handle_get_prediction_status(self, session_id):
        """Handle GET /api/predictions/{session_id}"""
        self._send_json_response({
            "success": True,
            "data": {"session_id": session_id, "status": "pending"},
            "message": "Prediction status endpoint - implementation pending"
        })

    def _handle_execute_prediction(self, session_id, body):
        """Handle POST /api/predictions/{session_id}/execute"""
        self._send_json_response({
            "success": True,
            "data": {"session_id": session_id},
            "message": "Prediction execution endpoint - implementation pending"
        })

    def _handle_file_upload(self):
        """Handle POST /api/upload"""
        self._send_json_response({
            "success": True,
            "data": {"session_id": f"upload_{uuid.uuid4().hex[:8]}"},
            "message": "File upload endpoint - implementation pending"
        })

    def _handle_analyze_dataset(self, session_id, body):
        """Handle POST /api/dataset/{session_id}/analyze"""
        self._send_json_response({
            "success": True,
            "data": {"session_id": session_id},
            "message": "Dataset analysis endpoint - implementation pending"
        })

    def _handle_predict_from_dataset(self, session_id, body):
        """Handle POST /api/dataset/{session_id}/predict"""
        self._send_json_response({
            "success": True,
            "data": {"session_id": session_id},
            "message": "Dataset prediction endpoint - implementation pending"
        })

    def _handle_get_available_models(self):
        """Handle GET /models"""
        self._send_json_response({
            "models": [
                {
                    "name": "SARIMA",
                    "description": "Seasonal AutoRegressive Integrated Moving Average model",
                    "supported_frequencies": ["D", "W", "M", "Q", "Y"],
                    "parameters": {"order": "(1,1,1)", "seasonal_order": "(1,1,1,12)"}
                },
                {
                    "name": "LSTM",
                    "description": "Long Short-Term Memory neural network",
                    "supported_frequencies": ["D", "W", "M"],
                    "parameters": {"lookback_window": "3", "epochs": "100"}
                },
                {
                    "name": "Prophet",
                    "description": "Facebook Prophet forecasting model",
                    "supported_frequencies": ["D", "W", "M"],
                    "parameters": {"yearly_seasonality": "True"}
                },
                {
                    "name": "XGBoost",
                    "description": "Extreme Gradient Boosting regression model",
                    "supported_frequencies": ["D", "W", "M"],
                    "parameters": {"n_lags": "3", "n_estimators": "100"}
                },
                {
                    "name": "MovingAverage",
                    "description": "Exponential weighted moving average",
                    "supported_frequencies": ["D", "W", "M", "Q"],
                    "parameters": {"window": "3", "method": "ewma"}
                }
            ]
        })

    def _handle_get_intelligence_opportunities(self, query_params):
        """Handle GET /api/intelligence/opportunities"""
        self._send_json_response({
            "success": True,
            "data": [],
            "message": "Intelligence opportunities endpoint - implementation pending"
        })

    def _handle_sync_wren_questions(self):
        """Handle POST /api/intelligence/sync"""
        self._send_json_response({
            "success": True,
            "data": {"synced": 0},
            "message": "Wren questions sync endpoint - implementation pending"
        })


class UnifiedHTTPServer:
    """Unified HTTP Server for KDAPT Prediction Service"""

    def __init__(self, host: str = "0.0.0.0", port: int = 8001):
        self.host = host
        self.port = port
        self.server = None
        self.server_thread = None

    async def start(self):
        """Start the unified HTTP server"""
        try:
            # Initialize session manager
            await session_manager.initialize()

            logger.info(f"Starting Unified HTTP server on {self.host}:{self.port}")

            # Create and start HTTP server in a separate thread
            def run_server():
                self.server = HTTPServer((self.host, self.port), UnifiedHTTPHandler)
                logger.info(f"Unified HTTP server started on http://{self.host}:{self.port}")
                logger.info("Available endpoints:")
                logger.info("  Sessions: GET/POST /api/sessions, GET /api/sessions/{id}")
                logger.info("  Questions: GET /api/questions/ready, POST /api/questions/analyze")
                logger.info("  Predictions: GET /api/predictions/{id}, POST /api/predictions/{id}/execute")
                logger.info("  Models: GET /models")
                logger.info("  Health: GET /health")
                self.server.serve_forever()

            self.server_thread = threading.Thread(target=run_server, daemon=True)
            self.server_thread.start()

            # Keep the main thread alive
            while True:
                await asyncio.sleep(1)

        except Exception as e:
            logger.error(f"Error starting unified HTTP server: {e}")
            raise

    async def stop(self):
        """Stop the unified HTTP server"""
        try:
            if self.server:
                logger.info("Shutting down Unified HTTP server...")
                self.server.shutdown()
                self.server.server_close()

            if self.server_thread and self.server_thread.is_alive():
                self.server_thread.join(timeout=5)

            logger.info("Unified HTTP server shut down complete")
        except Exception as e:
            logger.error(f"Error stopping unified HTTP server: {e}")