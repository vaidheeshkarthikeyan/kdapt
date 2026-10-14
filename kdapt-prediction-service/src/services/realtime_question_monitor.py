"""
KDAPT Real-time Question Intelligence Monitor

This module provides real-time monitoring of wren-ui-latest questions
and automatically triggers prediction workflows for suitable queries.
"""

import asyncio
import asyncpg
import json
import re
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, asdict
from enum import Enum

from ..config import settings
from ..logger import logger
from .question_processor import QuestionProcessor, SourceType, QuestionStatus


class PredictionTriggerType(str, Enum):
    TEMPORAL_PATTERN = "temporal_pattern"
    FORECASTING_KEYWORDS = "forecasting_keywords"
    TREND_ANALYSIS = "trend_analysis"
    SEASONAL_ANALYSIS = "seasonal_analysis"
    COMPARATIVE_ANALYSIS = "comparative_analysis"


@dataclass
class QuestionIntelligence:
    """Intelligence extracted from a question for prediction suitability"""
    question_id: int
    thread_id: Optional[int]
    question_text: str
    sql_query: Optional[str]
    prediction_score: float
    trigger_types: List[PredictionTriggerType]
    temporal_columns: List[str]
    metric_columns: List[str]
    suggested_periods: int
    suggested_frequency: str
    confidence_level: float
    reasoning: str


class RealtimeQuestionMonitor:
    """
    Monitors wren-ui-latest for new questions and automatically
    identifies prediction opportunities using advanced intelligence
    """

    def __init__(self):
        self.wren_db_pool: Optional[asyncpg.Pool] = None
        self.prediction_db_pool: Optional[asyncpg.Pool] = None
        self.question_processor = QuestionProcessor()
        self.monitoring = False
        self.processed_questions: Set[int] = set()

        # Enhanced pattern matching for prediction opportunities
        self.temporal_patterns = [
            r'\b(over time|trend|trending|growth|decline|increase|decrease)\b',
            r'\b(forecast|predict|future|next|upcoming|expected)\b',
            r'\b(weekly|monthly|quarterly|yearly|annual|seasonal)\b',
            r'\b(last \d+|past \d+|next \d+|in \d+ months?|in \d+ years?)\b',
            r'\b(compare.*(year|month|quarter|period))\b'
        ]

        self.temporal_keywords = {
            'date', 'time', 'created_at', 'updated_at', 'timestamp',
            'year', 'month', 'quarter', 'week', 'day',
            'sales_date', 'order_date', 'transaction_date'
        }

        self.metric_keywords = {
            'revenue', 'sales', 'profit', 'cost', 'count', 'total',
            'amount', 'quantity', 'volume', 'price', 'value',
            'rate', 'percentage', 'ratio', 'average', 'sum'
        }

    async def initialize(self):
        """Initialize database connections"""
        try:
            enable_wren_db = os.getenv('ENABLE_WREN_DB', 'false').lower() in ('1', 'true', 'yes', 'y', 'on')

            # Initialize Wren database pool only when enabled (GraphQL-first default is disabled)
            if enable_wren_db:
                wren_url = settings.effective_wren_database_url or os.getenv('WREN_DATABASE_URL')
                if not wren_url:
                    logger.warning("Realtime monitor: ENABLE_WREN_DB=true but WREN_DATABASE_URL is not set; skipping Wren DB pool")
                else:
                    wren_url = wren_url.replace('postgres://', 'postgresql://')
                    self.wren_db_pool = await asyncpg.create_pool(
                        wren_url,
                        min_size=1,
                        max_size=3
                    )
                    logger.info("Realtime monitor: Wren database pool initialized")
            else:
                logger.info("Realtime monitor: Wren DB access disabled (ENABLE_WREN_DB=false)")

            # Initialize prediction database pool (kdapt)
            if settings.database_url:
                pred_url = settings.database_url.replace('postgres://', 'postgresql://')
                self.prediction_db_pool = await asyncpg.create_pool(
                    pred_url,
                    min_size=1,
                    max_size=3
                )
                logger.info("Realtime monitor: Prediction database pool initialized")

            # Initialize question processor
            await self.question_processor.initialize()

        except Exception as e:
            logger.error(f"Failed to initialize realtime question monitor: {e}")
            raise

    async def close(self):
        """Close database connections"""
        self.monitoring = False

        if self.wren_db_pool:
            await self.wren_db_pool.close()
        if self.prediction_db_pool:
            await self.prediction_db_pool.close()
        if self.question_processor:
            await self.question_processor.close_db()

    async def start_monitoring(self, poll_interval: int = 30):
        """
        Start real-time monitoring of wren-ui questions

        Args:
            poll_interval: Seconds between database polls
        """
        logger.info("Starting realtime question monitoring...")
        self.monitoring = True

        while self.monitoring:
            try:
                await self._poll_new_questions()
                await asyncio.sleep(poll_interval)

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(poll_interval * 2)  # Back off on error

    def stop_monitoring(self):
        """Stop the monitoring process"""
        logger.info("Stopping realtime question monitoring...")
        self.monitoring = False

    async def _poll_new_questions(self):
        """Poll for new questions and responses from wren-ui"""
        if not self.wren_db_pool:
            return

        try:
            async with self.wren_db_pool.acquire() as conn:
                # Check for new thread responses (completed AI answers)
                response_query = """
                    SELECT
                        tr.id, tr.thread_id, tr.question, tr.sql,
                        tr.response, tr.created_at, tr.status,
                        t.summary as thread_summary,
                        t.project_id
                    FROM thread_response tr
                    JOIN thread t ON tr.thread_id = t.id
                    WHERE tr.status = 'success'
                    AND tr.created_at > NOW() - INTERVAL '1 hour'
                    AND tr.sql IS NOT NULL
                    ORDER BY tr.created_at DESC
                    LIMIT 10
                """

                responses = await conn.fetch(response_query)

                for response in responses:
                    response_id = response['id']

                    # Skip if already processed
                    if response_id in self.processed_questions:
                        continue

                    # Analyze question for prediction potential
                    intelligence = await self._analyze_question_intelligence(response)

                    if intelligence and intelligence.prediction_score > 0.6:
                        logger.info(f"Found prediction opportunity: {intelligence.question_text[:100]}...")

                        # Automatically create prediction opportunity
                        await self._create_prediction_opportunity(intelligence)

                    self.processed_questions.add(response_id)

        except Exception as e:
            logger.error(f"Error polling new questions: {e}")

    async def _analyze_question_intelligence(self, response: Dict[str, Any]) -> Optional[QuestionIntelligence]:
        """
        Analyze a question response for prediction intelligence

        Args:
            response: Database record from thread_response table

        Returns:
            QuestionIntelligence object if suitable for prediction, None otherwise
        """
        question_text = response.get('question', '').lower()
        sql_query = response.get('sql', '')

        if not question_text or not sql_query:
            return None

        # Calculate prediction score
        prediction_score = 0.0
        trigger_types = []
        temporal_columns = []
        metric_columns = []
        reasoning_parts = []

        # Check for temporal patterns in question text
        for pattern in self.temporal_patterns:
            if re.search(pattern, question_text, re.IGNORECASE):
                prediction_score += 0.2
                trigger_types.append(PredictionTriggerType.TEMPORAL_PATTERN)
                reasoning_parts.append(f"Found temporal pattern: {pattern}")

        # Check for forecasting keywords
        forecast_keywords = ['forecast', 'predict', 'future', 'trend', 'growth', 'decline']
        for keyword in forecast_keywords:
            if keyword in question_text:
                prediction_score += 0.25
                trigger_types.append(PredictionTriggerType.FORECASTING_KEYWORDS)
                reasoning_parts.append(f"Found forecasting keyword: {keyword}")

        # Analyze SQL query for temporal and metric columns
        sql_lower = sql_query.lower()

        # Look for temporal columns
        for temporal_col in self.temporal_keywords:
            if temporal_col in sql_lower:
                temporal_columns.append(temporal_col)
                prediction_score += 0.15
                reasoning_parts.append(f"Found temporal column: {temporal_col}")

        # Look for metric columns
        for metric_col in self.metric_keywords:
            if metric_col in sql_lower:
                metric_columns.append(metric_col)
                prediction_score += 0.1
                reasoning_parts.append(f"Found metric column: {metric_col}")

        # Check for GROUP BY with temporal columns (aggregation over time)
        if 'group by' in sql_lower and any(col in sql_lower for col in self.temporal_keywords):
            prediction_score += 0.2
            trigger_types.append(PredictionTriggerType.TREND_ANALYSIS)
            reasoning_parts.append("Found temporal aggregation (GROUP BY)")

        # Check for ORDER BY with temporal columns (time series)
        if 'order by' in sql_lower and any(col in sql_lower for col in self.temporal_keywords):
            prediction_score += 0.15
            reasoning_parts.append("Found temporal ordering (ORDER BY)")

        # Determine suggested prediction parameters
        suggested_periods = 30  # Default
        suggested_frequency = "daily"  # Default

        if 'month' in question_text or 'monthly' in question_text:
            suggested_periods = 12
            suggested_frequency = "monthly"
        elif 'quarter' in question_text or 'quarterly' in question_text:
            suggested_periods = 8
            suggested_frequency = "quarterly"
        elif 'year' in question_text or 'yearly' in question_text:
            suggested_periods = 5
            suggested_frequency = "yearly"
        elif 'week' in question_text or 'weekly' in question_text:
            suggested_periods = 52
            suggested_frequency = "weekly"

        # Only return if score is meaningful
        if prediction_score < 0.4:
            return None

        return QuestionIntelligence(
            question_id=response['id'],
            thread_id=response.get('thread_id'),
            question_text=response['question'],
            sql_query=response['sql'],
            prediction_score=min(prediction_score, 1.0),
            trigger_types=list(set(trigger_types)),  # Remove duplicates
            temporal_columns=temporal_columns,
            metric_columns=metric_columns,
            suggested_periods=suggested_periods,
            suggested_frequency=suggested_frequency,
            confidence_level=min(prediction_score * 0.8, 0.95),  # Conservative confidence
            reasoning="; ".join(reasoning_parts)
        )

    async def _create_prediction_opportunity(self, intelligence: QuestionIntelligence):
        """
        Create a prediction opportunity in the prediction database

        Args:
            intelligence: QuestionIntelligence object with analysis results
        """
        if not self.prediction_db_pool:
            return

        try:
            async with self.prediction_db_pool.acquire() as conn:
                # Check if we already have this question
                existing = await conn.fetchval(
                    "SELECT id FROM questions WHERE source_question_id = $1 AND source_type = 'thread_response'",
                    intelligence.question_id
                )

                if existing:
                    logger.debug(f"Question {intelligence.question_id} already processed")
                    return

                # Insert new prediction opportunity
                question_id = await conn.fetchval("""
                    INSERT INTO questions (
                        source_question_id, source_type, project_id,
                        original_question, original_sql,
                        suggested_prediction_question,
                        data_analysis, prediction_config,
                        confidence_score, status,
                        created_at, updated_at
                    ) VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $11
                    ) RETURNING id
                """,
                    intelligence.question_id,
                    SourceType.THREAD_RESPONSE.value,
                    None,  # project_id - could be extracted from response
                    intelligence.question_text,
                    intelligence.sql_query,
                    self._generate_prediction_question(intelligence),
                    json.dumps({
                        "temporal_columns": intelligence.temporal_columns,
                        "metric_columns": intelligence.metric_columns,
                        "trigger_types": [t.value for t in intelligence.trigger_types],
                        "reasoning": intelligence.reasoning
                    }),
                    json.dumps({
                        "suggested_periods": intelligence.suggested_periods,
                        "suggested_frequency": intelligence.suggested_frequency,
                        "confidence_level": intelligence.confidence_level,
                        "models": ["sarima", "prophet"],  # Default models
                        "auto_seasonality": True,
                        "auto_trend": True
                    }),
                    intelligence.prediction_score,
                    QuestionStatus.READY.value,
                    datetime.utcnow(),
                )

                logger.info(f"Created prediction opportunity {question_id} for question: {intelligence.question_text[:100]}...")

        except Exception as e:
            logger.error(f"Error creating prediction opportunity: {e}")

    def _generate_prediction_question(self, intelligence: QuestionIntelligence) -> str:
        """
        Generate a prediction-focused version of the original question

        Args:
            intelligence: QuestionIntelligence with analysis results

        Returns:
            Enhanced question text focused on prediction
        """
        original = intelligence.question_text

        # If already prediction-focused, return as-is
        if any(keyword in original.lower() for keyword in ['forecast', 'predict', 'future', 'trend']):
            return original

        # Try to convert to prediction question
        if intelligence.metric_columns and intelligence.temporal_columns:
            primary_metric = intelligence.metric_columns[0] if intelligence.metric_columns else "value"

            if intelligence.suggested_frequency == "monthly":
                return f"Forecast the monthly {primary_metric} for the next {intelligence.suggested_periods} months"
            elif intelligence.suggested_frequency == "quarterly":
                return f"Predict the quarterly {primary_metric} trends for the next {intelligence.suggested_periods} quarters"
            elif intelligence.suggested_frequency == "yearly":
                return f"Project the annual {primary_metric} for the next {intelligence.suggested_periods} years"
            else:
                return f"Forecast the daily {primary_metric} for the next {intelligence.suggested_periods} days"

        return f"Generate predictions based on: {original}"

    async def get_recent_opportunities(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recently identified prediction opportunities

        Args:
            limit: Maximum number of opportunities to return

        Returns:
            List of prediction opportunities
        """
        if not self.prediction_db_pool:
            return []

        try:
            async with self.prediction_db_pool.acquire() as conn:
                opportunities = await conn.fetch("""
                    SELECT
                        id, source_question_id, original_question,
                        suggested_prediction_question, confidence_score,
                        data_analysis, prediction_config, status,
                        created_at
                    FROM questions
                    WHERE source_type = 'thread_response'
                    AND status = 'ready'
                    ORDER BY created_at DESC
                    LIMIT $1
                """, limit)

                return [dict(row) for row in opportunities]

        except Exception as e:
            logger.error(f"Error fetching recent opportunities: {e}")
            return []


# Global instance for the realtime monitor
realtime_monitor = RealtimeQuestionMonitor()
