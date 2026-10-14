"""
WebSocket Manager for Real-time Prediction Updates
Provides real-time updates for prediction progress and results
"""

import asyncio
import json
import weakref
from typing import Dict, Set, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime

from .logger import logger


class ConnectionManager:
    """Manages WebSocket connections and broadcasts"""

    def __init__(self):
        # Use WeakSet to avoid memory leaks
        self.active_connections: Set[WebSocket] = set()
        # Track sessions that clients are subscribed to
        self.session_subscribers: Dict[str, Set[WebSocket]] = {}
        # Track which sessions each connection is subscribed to
        self.connection_sessions: Dict[WebSocket, Set[str]] = {}

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a new WebSocket connection"""
        await websocket.accept()
        self.active_connections.add(websocket)
        self.connection_sessions[websocket] = set()
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

            # Clean up session subscriptions
            if websocket in self.connection_sessions:
                sessions = self.connection_sessions[websocket].copy()
                for session_id in sessions:
                    self.unsubscribe_from_session(websocket, session_id)
                del self.connection_sessions[websocket]

        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    def subscribe_to_session(self, websocket: WebSocket, session_id: str) -> None:
        """Subscribe a connection to updates for a specific session"""
        if session_id not in self.session_subscribers:
            self.session_subscribers[session_id] = set()

        self.session_subscribers[session_id].add(websocket)
        self.connection_sessions[websocket].add(session_id)

        logger.debug(f"WebSocket subscribed to session {session_id}")

    def unsubscribe_from_session(self, websocket: WebSocket, session_id: str) -> None:
        """Unsubscribe a connection from a session"""
        if session_id in self.session_subscribers:
            self.session_subscribers[session_id].discard(websocket)

            # Clean up empty session
            if not self.session_subscribers[session_id]:
                del self.session_subscribers[session_id]

        if websocket in self.connection_sessions:
            self.connection_sessions[websocket].discard(session_id)

        logger.debug(f"WebSocket unsubscribed from session {session_id}")

    async def send_personal_message(self, message: Dict[str, Any], websocket: WebSocket) -> None:
        """Send a message to a specific connection"""
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            self.disconnect(websocket)

    async def broadcast_to_session(self, session_id: str, message: Dict[str, Any]) -> None:
        """Broadcast a message to all connections subscribed to a session"""
        if session_id not in self.session_subscribers:
            return

        disconnected = set()
        subscribers = self.session_subscribers[session_id].copy()

        for websocket in subscribers:
            try:
                await websocket.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error broadcasting to session {session_id}: {e}")
                disconnected.add(websocket)

        # Clean up disconnected websockets
        for websocket in disconnected:
            self.disconnect(websocket)

    async def broadcast_to_all(self, message: Dict[str, Any]) -> None:
        """Broadcast a message to all active connections"""
        disconnected = set()
        connections = self.active_connections.copy()

        for websocket in connections:
            try:
                await websocket.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error broadcasting to all: {e}")
                disconnected.add(websocket)

        # Clean up disconnected websockets
        for websocket in disconnected:
            self.disconnect(websocket)

    def get_session_subscriber_count(self, session_id: str) -> int:
        """Get the number of subscribers for a session"""
        return len(self.session_subscribers.get(session_id, set()))

    def get_total_connections(self) -> int:
        """Get the total number of active connections"""
        return len(self.active_connections)


# Global connection manager instance
manager = ConnectionManager()


class PredictionUpdatesBroadcaster:
    """Handles broadcasting prediction updates via WebSocket"""

    @staticmethod
    async def send_prediction_started(session_id: str, config: Dict[str, Any]) -> None:
        """Notify that a prediction has started"""
        message = {
            "type": "prediction_started",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "config": config,
                "status": "started"
            }
        }
        await manager.broadcast_to_session(session_id, message)
        logger.info(f"Broadcasted prediction start for session {session_id}")

    @staticmethod
    async def send_prediction_progress(session_id: str, progress: int, current_model: Optional[str] = None) -> None:
        """Send prediction progress update"""
        message = {
            "type": "prediction_progress",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "progress_percentage": progress,
                "current_model": current_model,
                "status": "running"
            }
        }
        await manager.broadcast_to_session(session_id, message)

    @staticmethod
    async def send_model_completed(session_id: str, model_name: str, metrics: Dict[str, Any]) -> None:
        """Send notification that a model has completed"""
        message = {
            "type": "model_completed",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "model_name": model_name,
                "metrics": metrics,
                "status": "model_completed"
            }
        }
        await manager.broadcast_to_session(session_id, message)

    @staticmethod
    async def send_prediction_completed(session_id: str, results: Dict[str, Any]) -> None:
        """Send notification that prediction is complete"""
        message = {
            "type": "prediction_completed",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "results": results,
                "status": "completed"
            }
        }
        await manager.broadcast_to_session(session_id, message)
        logger.info(f"Broadcasted prediction completion for session {session_id}")

    @staticmethod
    async def send_prediction_failed(session_id: str, error: str) -> None:
        """Send notification that prediction failed"""
        message = {
            "type": "prediction_failed",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "error": error,
                "status": "failed"
            }
        }
        await manager.broadcast_to_session(session_id, message)
        logger.error(f"Broadcasted prediction failure for session {session_id}: {error}")

    @staticmethod
    async def send_question_analyzed(question_id: int, analysis: Dict[str, Any]) -> None:
        """Send notification that a question has been analyzed"""
        message = {
            "type": "question_analyzed",
            "question_id": question_id,
            "timestamp": datetime.now().isoformat(),
            "data": analysis
        }
        await manager.broadcast_to_all(message)

    @staticmethod
    async def send_system_status(status: Dict[str, Any]) -> None:
        """Send system status update"""
        message = {
            "type": "system_status",
            "timestamp": datetime.now().isoformat(),
            "data": status
        }
        await manager.broadcast_to_all(message)


async def websocket_endpoint(websocket: WebSocket) -> None:
    """Main WebSocket endpoint handler"""
    await manager.connect(websocket)

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()

            try:
                message = json.loads(data)
                await handle_client_message(websocket, message)
            except json.JSONDecodeError:
                await manager.send_personal_message({
                    "type": "error",
                    "message": "Invalid JSON format"
                }, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)


async def handle_client_message(websocket: WebSocket, message: Dict[str, Any]) -> None:
    """Handle incoming messages from WebSocket clients"""
    try:
        message_type = message.get("type")

        if message_type == "subscribe":
            # Subscribe to session updates
            session_id = message.get("session_id")
            if session_id:
                manager.subscribe_to_session(websocket, session_id)
                await manager.send_personal_message({
                    "type": "subscribed",
                    "session_id": session_id,
                    "message": f"Subscribed to updates for session {session_id}"
                }, websocket)

        elif message_type == "unsubscribe":
            # Unsubscribe from session updates
            session_id = message.get("session_id")
            if session_id:
                manager.unsubscribe_from_session(websocket, session_id)
                await manager.send_personal_message({
                    "type": "unsubscribed",
                    "session_id": session_id,
                    "message": f"Unsubscribed from session {session_id}"
                }, websocket)

        elif message_type == "ping":
            # Respond to ping with pong
            await manager.send_personal_message({
                "type": "pong",
                "timestamp": datetime.now().isoformat()
            }, websocket)

        elif message_type == "get_status":
            # Send current connection status
            await manager.send_personal_message({
                "type": "status",
                "connections": manager.get_total_connections(),
                "subscriptions": len(manager.connection_sessions.get(websocket, set()))
            }, websocket)

        else:
            await manager.send_personal_message({
                "type": "error",
                "message": f"Unknown message type: {message_type}"
            }, websocket)

    except Exception as e:
        logger.error(f"Error handling client message: {e}")
        await manager.send_personal_message({
            "type": "error",
            "message": "Error processing message"
        }, websocket)