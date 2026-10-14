import asyncio
import json
import uuid
import time
import hashlib
import hmac
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from enum import Enum
import aiohttp
from urllib.parse import urlparse
from sqlalchemy import text

from .database import db_manager
from ..logger import logger


class WebhookEvent(Enum):
    """Types of webhook events"""
    PREDICTION_CREATED = "prediction.created"
    PREDICTION_STARTED = "prediction.started"
    PREDICTION_PROGRESS = "prediction.progress"
    PREDICTION_COMPLETED = "prediction.completed"
    PREDICTION_FAILED = "prediction.failed"
    SESSION_CREATED = "session.created"
    SESSION_UPDATED = "session.updated"


class WebhookManager:
    """Manages webhook subscriptions and delivery"""

    def __init__(self):
        self.active_webhooks: Dict[str, Dict] = {}
        self.delivery_queue: asyncio.Queue = asyncio.Queue()
        self.delivery_worker_running = False

    async def register_webhook(
        self,
        url: str,
        events: List[str],
        secret: Optional[str] = None,
        description: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        retry_config: Optional[Dict] = None
    ) -> str:
        """
        Register a new webhook endpoint

        Args:
            url: The webhook URL to POST to
            events: List of events to subscribe to
            secret: Optional secret for HMAC signature verification
            description: Optional description of the webhook
            headers: Optional custom headers to include in webhook requests
            retry_config: Optional retry configuration

        Returns:
            webhook_id: Unique identifier for the webhook
        """
        webhook_id = str(uuid.uuid4())

        # Validate URL
        parsed_url = urlparse(url)
        if not parsed_url.scheme or not parsed_url.netloc:
            raise ValueError("Invalid webhook URL")

        # Validate events
        valid_events = [e.value for e in WebhookEvent]
        invalid_events = [e for e in events if e not in valid_events]
        if invalid_events:
            raise ValueError(f"Invalid events: {invalid_events}. Valid events: {valid_events}")

        webhook_data = {
            'webhook_id': webhook_id,
            'url': url,
            'events': events,
            'secret': secret,
            'description': description or f"Webhook for {parsed_url.netloc}",
            'headers': headers or {},
            'retry_config': retry_config or {
                'max_retries': 3,
                'initial_delay': 1.0,
                'backoff_factor': 2.0,
                'max_delay': 300.0
            },
            'status': 'active',
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow(),
            'total_deliveries': 0,
            'successful_deliveries': 0,
            'failed_deliveries': 0,
            'last_delivery_at': None,
            'last_error': None
        }

        try:
            # For now, always use in-memory storage (database table might not exist)
            self.active_webhooks[webhook_id] = webhook_data
            logger.info(f"Webhook {webhook_id} registered in memory")

            # TODO: Uncomment when webhooks table is created in database
            # try:
            #     # Save to database if available
            #     if db_manager.engine:
            #         await self._save_webhook_to_db(webhook_data)
            #         logger.info(f"Webhook {webhook_id} also saved to database")
            # except Exception as db_error:
            #     logger.warning(f"Could not save webhook to database: {db_error}")

            # Start delivery worker if not running
            if not self.delivery_worker_running:
                asyncio.create_task(self._delivery_worker())

            return webhook_id

        except Exception as e:
            logger.error(f"Error registering webhook: {e}")
            raise

    async def _save_webhook_to_db(self, webhook_data: Dict) -> None:
        """Save webhook to database"""
        query = """
            INSERT INTO webhooks (
                webhook_id, url, events, secret, description, headers, retry_config,
                status, created_at, updated_at, total_deliveries, successful_deliveries,
                failed_deliveries
            ) VALUES (
                :webhook_id, :url, :events, :secret, :description, :headers, :retry_config,
                :status, :created_at, :updated_at, :total_deliveries, :successful_deliveries,
                :failed_deliveries
            )
        """

        params = {
            **webhook_data,
            'events': json.dumps(webhook_data['events']),
            'headers': json.dumps(webhook_data['headers']),
            'retry_config': json.dumps(webhook_data['retry_config'])
        }

        with db_manager.engine.connect() as conn:
            conn.execute(text(query), params)
            conn.commit()

    async def unregister_webhook(self, webhook_id: str) -> bool:
        """Unregister a webhook"""
        try:
            # Remove from memory first
            if webhook_id in self.active_webhooks:
                del self.active_webhooks[webhook_id]
                logger.info(f"Webhook {webhook_id} removed from memory")
                return True

            # TODO: Remove from database when table exists
            # try:
            #     if db_manager.engine:
            #         query = "DELETE FROM webhooks WHERE webhook_id = :webhook_id"
            #         with db_manager.engine.connect() as conn:
            #             result = conn.execute(text(query), {'webhook_id': webhook_id})
            #             conn.commit()
            #             if result.rowcount > 0:
            #                 logger.info(f"Webhook {webhook_id} removed from database")
            # except Exception as db_error:
            #     logger.warning(f"Could not remove webhook from database: {db_error}")

            return False

        except Exception as e:
            logger.error(f"Error unregistering webhook {webhook_id}: {e}")
            return False

    async def list_webhooks(
        self,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict]:
        """List registered webhooks"""
        try:
            # Use in-memory storage for now
            webhooks = list(self.active_webhooks.values())

            # Apply filters
            if status:
                webhooks = [w for w in webhooks if w.get('status') == status]

            # Sort and paginate
            webhooks.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)
            return webhooks[offset:offset + limit]

            # TODO: Use database when webhooks table exists
            # if db_manager.engine:
            #     ... database query code ...

        except Exception as e:
            logger.error(f"Error listing webhooks: {e}")
            return []

    async def trigger_webhook(
        self,
        event: WebhookEvent,
        data: Dict[str, Any],
        resource_id: Optional[str] = None
    ) -> None:
        """
        Trigger webhook delivery for an event

        Args:
            event: The webhook event type
            data: Event data to include in the payload
            resource_id: Optional resource ID (session_id, prediction_id, etc.)
        """
        try:
            # Get webhooks that are subscribed to this event
            subscribed_webhooks = await self._get_subscribed_webhooks(event.value)

            if not subscribed_webhooks:
                logger.debug(f"No webhooks subscribed to event: {event.value}")
                return

            # Create webhook payload
            payload = {
                'event': event.value,
                'timestamp': datetime.utcnow().isoformat(),
                'resource_id': resource_id,
                'data': data
            }

            # Queue delivery for each subscribed webhook
            for webhook in subscribed_webhooks:
                delivery_item = {
                    'webhook_id': webhook['webhook_id'],
                    'webhook_url': webhook['url'],
                    'webhook_secret': webhook.get('secret'),
                    'webhook_headers': webhook.get('headers', {}),
                    'retry_config': webhook.get('retry_config', {}),
                    'payload': payload,
                    'attempt': 1,
                    'created_at': datetime.utcnow()
                }

                await self.delivery_queue.put(delivery_item)
                logger.debug(f"Queued webhook delivery for {webhook['webhook_id']}")

        except Exception as e:
            logger.error(f"Error triggering webhook for event {event.value}: {e}")

    async def _get_subscribed_webhooks(self, event: str) -> List[Dict]:
        """Get webhooks subscribed to a specific event"""
        try:
            webhooks = await self.list_webhooks(status='active')
            return [w for w in webhooks if event in w.get('events', [])]
        except Exception as e:
            logger.error(f"Error getting subscribed webhooks for event {event}: {e}")
            return []

    async def _delivery_worker(self) -> None:
        """Background worker that delivers webhook payloads"""
        self.delivery_worker_running = True
        logger.info("Webhook delivery worker started")

        try:
            while True:
                try:
                    # Wait for delivery items
                    delivery_item = await self.delivery_queue.get()

                    # Process the delivery
                    await self._deliver_webhook(delivery_item)

                    # Mark task as done
                    self.delivery_queue.task_done()

                except asyncio.CancelledError:
                    logger.info("Webhook delivery worker cancelled")
                    break
                except Exception as e:
                    logger.error(f"Error in webhook delivery worker: {e}")
                    # Continue processing other items
                    continue

        finally:
            self.delivery_worker_running = False

    async def _deliver_webhook(self, delivery_item: Dict) -> None:
        """Deliver a webhook payload with retry logic"""
        webhook_id = delivery_item['webhook_id']
        webhook_url = delivery_item['webhook_url']
        webhook_secret = delivery_item['webhook_secret']
        webhook_headers = delivery_item['webhook_headers']
        retry_config = delivery_item['retry_config']
        payload = delivery_item['payload']
        attempt = delivery_item['attempt']

        try:
            # Prepare headers
            headers = {
                'Content-Type': 'application/json',
                'User-Agent': 'KDAPT-Webhooks/1.0',
                'X-Webhook-Event': payload['event'],
                'X-Webhook-Timestamp': payload['timestamp'],
                'X-Webhook-Attempt': str(attempt),
                **webhook_headers
            }

            # Add HMAC signature if secret is provided
            if webhook_secret:
                payload_json = json.dumps(payload, sort_keys=True)
                signature = hmac.new(
                    webhook_secret.encode(),
                    payload_json.encode(),
                    hashlib.sha256
                ).hexdigest()
                headers['X-Webhook-Signature'] = f"sha256={signature}"

            # Make the HTTP request
            timeout = aiohttp.ClientTimeout(total=30)  # 30 second timeout

            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    webhook_url,
                    json=payload,
                    headers=headers
                ) as response:
                    success = 200 <= response.status < 300

                    if success:
                        logger.info(f"Webhook {webhook_id} delivered successfully (status: {response.status})")
                        await self._update_webhook_stats(webhook_id, success=True)
                    else:
                        logger.warning(f"Webhook {webhook_id} failed with status {response.status}")
                        await self._handle_delivery_failure(delivery_item)

        except Exception as e:
            logger.error(f"Webhook {webhook_id} delivery error: {e}")
            await self._handle_delivery_failure(delivery_item)

    async def _handle_delivery_failure(self, delivery_item: Dict) -> None:
        """Handle webhook delivery failure with retry logic"""
        webhook_id = delivery_item['webhook_id']
        attempt = delivery_item['attempt']
        retry_config = delivery_item['retry_config']

        max_retries = retry_config.get('max_retries', 3)

        if attempt < max_retries:
            # Calculate retry delay
            initial_delay = retry_config.get('initial_delay', 1.0)
            backoff_factor = retry_config.get('backoff_factor', 2.0)
            max_delay = retry_config.get('max_delay', 300.0)

            delay = min(initial_delay * (backoff_factor ** (attempt - 1)), max_delay)

            logger.info(f"Retrying webhook {webhook_id} in {delay} seconds (attempt {attempt + 1}/{max_retries})")

            # Schedule retry
            delivery_item['attempt'] = attempt + 1
            await asyncio.sleep(delay)
            await self.delivery_queue.put(delivery_item)
        else:
            logger.error(f"Webhook {webhook_id} failed after {max_retries} attempts")
            await self._update_webhook_stats(webhook_id, success=False)

    async def _update_webhook_stats(self, webhook_id: str, success: bool) -> None:
        """Update webhook delivery statistics"""
        try:
            if db_manager.engine:
                if success:
                    query = """
                        UPDATE webhooks
                        SET successful_deliveries = successful_deliveries + 1,
                            total_deliveries = total_deliveries + 1,
                            last_delivery_at = :now,
                            last_error = NULL,
                            updated_at = :now
                        WHERE webhook_id = :webhook_id
                    """
                else:
                    query = """
                        UPDATE webhooks
                        SET failed_deliveries = failed_deliveries + 1,
                            total_deliveries = total_deliveries + 1,
                            last_error = 'Delivery failed after retries',
                            updated_at = :now
                        WHERE webhook_id = :webhook_id
                    """

                with db_manager.engine.connect() as conn:
                    conn.execute(text(query), {'webhook_id': webhook_id, 'now': datetime.utcnow()})
                    conn.commit()

            # Also update in-memory if present
            if webhook_id in self.active_webhooks:
                webhook = self.active_webhooks[webhook_id]
                webhook['total_deliveries'] = webhook.get('total_deliveries', 0) + 1
                if success:
                    webhook['successful_deliveries'] = webhook.get('successful_deliveries', 0) + 1
                    webhook['last_delivery_at'] = datetime.utcnow()
                    webhook['last_error'] = None
                else:
                    webhook['failed_deliveries'] = webhook.get('failed_deliveries', 0) + 1
                    webhook['last_error'] = 'Delivery failed after retries'
                webhook['updated_at'] = datetime.utcnow()

        except Exception as e:
            logger.error(f"Error updating webhook stats for {webhook_id}: {e}")


# Global webhook manager instance
webhook_manager = WebhookManager()