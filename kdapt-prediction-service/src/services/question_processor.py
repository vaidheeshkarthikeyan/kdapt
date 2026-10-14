"""
KDAPT Question Preprocessing Service

This module handles the analysis and preprocessing of questions from Wren-UI
to generate prediction opportunities and manage prediction workflows.
"""

import asyncio
import asyncpg
import json
import re
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from ..config import settings
from ..logger import logger


class QuestionStatus(str, Enum):
    PENDING = "pending"
    ANALYZING = "analyzing"
    ANALYZED = "analyzed"
    READY = "ready"
    ERROR = "error"
    ARCHIVED = "archived"


class SourceType(str, Enum):
    ASK = "ask"
    THREAD_RESPONSE = "thread_response"
    MANUAL = "manual"


@dataclass
class PreprocessedQuestion:
    id: Optional[int]
    source_question_id: Optional[int]
    source_type: SourceType
    project_id: Optional[int]
    original_question: str
    original_sql: Optional[str]
    suggested_prediction_question: str
    data_analysis: Dict[str, Any]
    prediction_config: Dict[str, Any]
    confidence_score: float
    status: QuestionStatus
    error_details: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    processed_at: Optional[datetime]


class QuestionProcessor:
    """Processes Wren-UI questions to generate prediction opportunities"""

    def __init__(self):
        self.db_pool: Optional[asyncpg.Pool] = None  # For prediction database
        self.wren_db_pool: Optional[asyncpg.Pool] = None  # For Wren database

        # Time-related keywords that indicate temporal analysis
        self.temporal_keywords = [
            'trend', 'trends', 'trending', 'growth', 'decline', 'increase', 'decrease',
            'daily', 'weekly', 'monthly', 'quarterly', 'yearly', 'annual',
            'last', 'previous', 'recent', 'over time', 'time series',
            'seasonal', 'seasonality', 'pattern', 'patterns',
            'forecast', 'predict', 'future', 'next', 'upcoming',
            'revenue', 'sales', 'profit', 'customers', 'users', 'visits'
        ]

        # SQL patterns that indicate time-series data
        self.temporal_sql_patterns = [
            r'ORDER\s+BY.*date',
            r'GROUP\s+BY.*date',
            r'WHERE.*date.*>=.*',
            r'DATE_TRUNC\(',
            r'EXTRACT\(',
            r'INTERVAL\s+',
            r'BETWEEN.*AND.*date'
        ]

    async def initialize_db(self):
        """Initialize database connection pools for both Wren and prediction databases"""
        try:
            # Initialize Wren database pool (for reading questions)
            wren_url = settings.effective_wren_database_url
            if wren_url:
                wren_url = wren_url.replace('postgres://', 'postgresql://')
                self.wren_db_pool = await asyncpg.create_pool(
                    wren_url,
                    min_size=1,
                    max_size=5
                )
                logger.info("Question processor Wren database pool initialized")
            else:
                logger.warning("No Wren database URL configured for question processor")

            # Initialize prediction database pool (for storing processed questions)
            if settings.database_url:
                pred_url = settings.database_url.replace('postgres://', 'postgresql://')
                self.db_pool = await asyncpg.create_pool(
                    pred_url,
                    min_size=1,
                    max_size=5
                )
                logger.info("Question processor prediction database pool initialized")
            else:
                logger.warning("No prediction database URL configured for question processor")

        except Exception as e:
            logger.error(f"Failed to initialize question processor databases: {e}")
            raise

    async def close_db(self):
        """Close database connection pools"""
        if self.db_pool:
            await self.db_pool.close()
            self.db_pool = None
        if self.wren_db_pool:
            await self.wren_db_pool.close()
            self.wren_db_pool = None

    async def analyze_wren_questions(self, project_id: Optional[int] = None) -> List[PreprocessedQuestion]:
        """
        Analyze existing Wren-UI questions and generate prediction opportunities

        Args:
            project_id: Optional project ID to filter questions

        Returns:
            List of preprocessed questions ready for prediction
        """
        if not self.wren_db_pool:
            raise RuntimeError("Wren database pool not initialized")

        async with self.wren_db_pool.acquire() as conn:
            # Fetch questions from ui.ask table
            ask_query = """
                SELECT id, project_id, question, sql, response, created_at
                FROM ui.ask
                WHERE ($1::int IS NULL OR project_id = $1)
                AND status = 'completed'
                ORDER BY created_at DESC
            """

            ask_questions = await conn.fetch(ask_query, project_id)

            # Fetch questions from ui.thread_response table
            thread_query = """
                SELECT tr.id, t.project_id, tr.question, tr.sql, NULL as response, tr.created_at
                FROM ui.thread_response tr
                JOIN ui.thread t ON tr.thread_id = t.id
                WHERE ($1::int IS NULL OR t.project_id = $1)
                AND tr.status = 'completed'
                ORDER BY tr.created_at DESC
            """

            thread_questions = await conn.fetch(thread_query, project_id)

            # Process all questions
            preprocessed_questions = []

            for question in ask_questions:
                processed = await self._process_single_question(
                    conn, question, SourceType.ASK
                )
                if processed:
                    preprocessed_questions.append(processed)

            for question in thread_questions:
                processed = await self._process_single_question(
                    conn, question, SourceType.THREAD_RESPONSE
                )
                if processed:
                    preprocessed_questions.append(processed)

            return preprocessed_questions

    async def _process_single_question(
        self,
        conn: asyncpg.Connection,
        question_record: asyncpg.Record,
        source_type: SourceType
    ) -> Optional[PreprocessedQuestion]:
        """
        Process a single question to determine if it's suitable for prediction

        Args:
            conn: Database connection
            question_record: Question record from database
            source_type: Type of source (ask or thread_response)

        Returns:
            PreprocessedQuestion if suitable for prediction, None otherwise
        """
        try:
            # Check if already processed
            existing = await conn.fetchrow(
                "SELECT id FROM prediction.preprocessed_questions WHERE source_question_id = $1 AND source_type = $2",
                question_record['id'], source_type.value
            )

            if existing:
                logger.debug(f"Question {question_record['id']} already processed")
                return None

            question_text = question_record['question']
            sql_text = question_record['sql']

            # Analyze question for temporal patterns
            temporal_score = self._analyze_temporal_patterns(question_text, sql_text)

            if temporal_score < 0.3:  # Not enough temporal indicators
                return None

            # Extract data characteristics from SQL
            data_analysis = await self._analyze_sql_query(conn, sql_text, question_record['project_id'])

            # Generate prediction question
            prediction_question = self._generate_prediction_question(question_text, data_analysis)

            # Generate prediction configuration
            prediction_config = self._generate_prediction_config(data_analysis)

            # Calculate overall confidence score
            confidence_score = self._calculate_confidence_score(temporal_score, data_analysis)

            # Create preprocessed question record
            preprocessed = PreprocessedQuestion(
                id=None,
                source_question_id=question_record['id'],
                source_type=source_type,
                project_id=question_record['project_id'],
                original_question=question_text,
                original_sql=sql_text,
                suggested_prediction_question=prediction_question,
                data_analysis=data_analysis,
                prediction_config=prediction_config,
                confidence_score=confidence_score,
                status=QuestionStatus.READY if confidence_score >= 0.7 else QuestionStatus.ANALYZED,
                error_details=None,
                created_at=None,
                updated_at=None,
                processed_at=None
            )

            # Store in database
            await self._store_preprocessed_question(conn, preprocessed)

            return preprocessed

        except Exception as e:
            logger.error(f"Error processing question {question_record['id']}: {e}")
            return None

    def _analyze_temporal_patterns(self, question_text: str, sql_text: Optional[str]) -> float:
        """
        Analyze question and SQL for temporal patterns

        Returns:
            Score between 0-1 indicating temporal relevance
        """
        score = 0.0

        # Check question text for temporal keywords
        question_lower = question_text.lower()
        temporal_matches = sum(1 for keyword in self.temporal_keywords if keyword in question_lower)
        score += min(temporal_matches * 0.2, 0.6)  # Max 0.6 from keywords

        # Check SQL for temporal patterns
        if sql_text:
            sql_upper = sql_text.upper()
            sql_matches = sum(1 for pattern in self.temporal_sql_patterns
                            if re.search(pattern, sql_upper, re.IGNORECASE))
            score += min(sql_matches * 0.15, 0.4)  # Max 0.4 from SQL patterns

        return min(score, 1.0)

    async def _analyze_sql_query(
        self,
        conn: asyncpg.Connection,
        sql_text: Optional[str],
        project_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Analyze SQL query to extract data characteristics for prediction

        Returns:
            Dictionary containing data analysis results
        """
        analysis = {
            'has_time_dimension': False,
            'date_columns': [],
            'numeric_columns': [],
            'aggregations': [],
            'frequency_hint': None,
            'table_references': [],
            'data_quality': {}
        }

        if not sql_text:
            return analysis

        try:
            # Extract table references
            table_matches = re.findall(r'FROM\s+(\w+)', sql_text, re.IGNORECASE)
            analysis['table_references'] = table_matches

            # Look for date-related columns and functions
            date_patterns = [
                r'(\w*date\w*)',
                r'(\w*time\w*)',
                r'(\w*created\w*)',
                r'(\w*updated\w*)',
                r'DATE_TRUNC\([^,]+,\s*(\w+)\)',
                r'EXTRACT\([^,]+\s+FROM\s+(\w+)\)'
            ]

            for pattern in date_patterns:
                matches = re.findall(pattern, sql_text, re.IGNORECASE)
                analysis['date_columns'].extend([m for m in matches if m])

            # Look for numeric aggregations
            agg_patterns = [
                r'(SUM|AVG|COUNT|MAX|MIN)\s*\(\s*(\w+)\s*\)',
                r'(\w+)\s*\)\s*as\s*(\w+)'
            ]

            for pattern in agg_patterns:
                matches = re.findall(pattern, sql_text, re.IGNORECASE)
                analysis['aggregations'].extend(matches)

            # Infer frequency from GROUP BY patterns
            if 'DATE_TRUNC' in sql_text.upper():
                if "'day'" in sql_text.lower():
                    analysis['frequency_hint'] = 'daily'
                elif "'week'" in sql_text.lower():
                    analysis['frequency_hint'] = 'weekly'
                elif "'month'" in sql_text.lower():
                    analysis['frequency_hint'] = 'monthly'
                elif "'quarter'" in sql_text.lower():
                    analysis['frequency_hint'] = 'quarterly'
                elif "'year'" in sql_text.lower():
                    analysis['frequency_hint'] = 'yearly'

            analysis['has_time_dimension'] = len(analysis['date_columns']) > 0

        except Exception as e:
            logger.error(f"Error analyzing SQL: {e}")

        return analysis

    def _generate_prediction_question(self, original_question: str, data_analysis: Dict[str, Any]) -> str:
        """
        Generate a prediction-focused question based on the original question

        Args:
            original_question: Original question from Wren-UI
            data_analysis: Analysis results from SQL

        Returns:
            Generated prediction question
        """
        # Extract key entities and metrics from the original question
        question_lower = original_question.lower()

        # Common transformation patterns
        transforms = [
            (r'what (was|were) the (.+) (last|previous) (.+)', r'What will the \2 be next \4?'),
            (r'how much (.+) did we (.+) (last|previous) (.+)', r'How much \1 will we \2 next \4?'),
            (r'show me (.+) trends', r'Predict \1 trends for the next period'),
            (r'(.+) over time', r'Forecast \1 for future periods'),
            (r'(.+) by (month|quarter|year)', r'Predict \1 by \2 for upcoming periods'),
        ]

        # Try pattern matching first
        for pattern, replacement in transforms:
            if re.search(pattern, question_lower):
                return re.sub(pattern, replacement, question_lower).capitalize()

        # Fallback: generic prediction question
        if 'revenue' in question_lower or 'sales' in question_lower:
            return "Predict future revenue/sales trends based on historical patterns"
        elif 'customer' in question_lower or 'user' in question_lower:
            return "Forecast customer/user growth patterns"
        elif 'growth' in question_lower:
            return "Predict growth trajectory for the coming periods"
        else:
            return f"Generate predictions based on the pattern: {original_question}"

    def _generate_prediction_config(self, data_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate prediction configuration based on data analysis

        Args:
            data_analysis: Results from SQL analysis

        Returns:
            Prediction configuration dictionary
        """
        config = {
            'suggested_models': ['sarima', 'prophet', 'lstm'],
            'default_periods': 30,
            'confidence_interval': 0.95,
            'features': []
        }

        # Set date column if available
        if data_analysis['date_columns']:
            config['date_column'] = data_analysis['date_columns'][0]

        # Set target column from aggregations
        if data_analysis['aggregations']:
            # Try to find numeric aggregation
            for agg in data_analysis['aggregations']:
                if isinstance(agg, tuple) and len(agg) >= 2:
                    if agg[0].upper() in ['SUM', 'AVG', 'COUNT']:
                        config['target_column'] = agg[1] if len(agg) > 1 else 'value'
                        break

        # Set frequency
        if data_analysis['frequency_hint']:
            config['frequency'] = data_analysis['frequency_hint']
        else:
            config['frequency'] = 'daily'  # Default

        # Adjust default periods based on frequency
        frequency_periods = {
            'daily': 30,
            'weekly': 12,
            'monthly': 12,
            'quarterly': 8,
            'yearly': 3
        }
        config['default_periods'] = frequency_periods.get(config['frequency'], 30)

        return config

    def _calculate_confidence_score(self, temporal_score: float, data_analysis: Dict[str, Any]) -> float:
        """
        Calculate overall confidence score for prediction suitability

        Args:
            temporal_score: Score from temporal pattern analysis
            data_analysis: Results from data analysis

        Returns:
            Confidence score between 0-1
        """
        score = temporal_score * 0.4  # 40% from temporal patterns

        # Add points for data characteristics
        if data_analysis['has_time_dimension']:
            score += 0.3

        if data_analysis['date_columns']:
            score += 0.1

        if data_analysis['aggregations']:
            score += 0.1

        if data_analysis['frequency_hint']:
            score += 0.1

        return min(score, 1.0)

    async def _store_preprocessed_question(
        self,
        conn: asyncpg.Connection,
        question: PreprocessedQuestion
    ) -> int:
        """
        Store preprocessed question in database

        Args:
            conn: Database connection
            question: PreprocessedQuestion to store

        Returns:
            ID of stored question
        """
        query = """
            INSERT INTO prediction.preprocessed_questions (
                source_question_id, source_type, project_id, original_question,
                original_sql, suggested_prediction_question, data_analysis,
                prediction_config, confidence_score, status, processed_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, NOW())
            RETURNING id
        """

        result = await conn.fetchrow(
            query,
            question.source_question_id,
            question.source_type.value,
            question.project_id,
            question.original_question,
            question.original_sql,
            question.suggested_prediction_question,
            json.dumps(question.data_analysis),
            json.dumps(question.prediction_config),
            question.confidence_score,
            question.status.value
        )

        return result['id']

    async def get_ready_questions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get questions that are ready for prediction

        Args:
            limit: Maximum number of questions to return

        Returns:
            List of ready questions
        """
        if not self.db_pool:
            raise RuntimeError("Database pool not initialized")

        async with self.db_pool.acquire() as conn:
            query = """
                SELECT
                    pq.*,
                    COUNT(pr.id) as prediction_count,
                    MAX(pr.completed_at) as last_prediction_at
                FROM prediction.preprocessed_questions pq
                LEFT JOIN prediction.prediction_requests pr ON pq.id = pr.question_id
                WHERE pq.status = 'ready' AND pq.confidence_score >= 0.7
                GROUP BY pq.id
                ORDER BY pq.confidence_score DESC, pq.created_at DESC
                LIMIT $1
            """

            results = await conn.fetch(query, limit)

            questions = []
            for row in results:
                question = {
                    'id': row['id'],
                    'source_question_id': row['source_question_id'],
                    'source_type': row['source_type'],
                    'project_id': row['project_id'],
                    'original_question': row['original_question'],
                    'suggested_prediction_question': row['suggested_prediction_question'],
                    'confidence_score': float(row['confidence_score']),
                    'prediction_config': json.loads(row['prediction_config']) if row['prediction_config'] else {},
                    'prediction_count': row['prediction_count'],
                    'last_prediction_at': row['last_prediction_at'],
                    'created_at': row['created_at'].isoformat() if row['created_at'] else None
                }
                questions.append(question)

            return questions

    async def get_question_by_id(self, question_id: int) -> Optional[Dict[str, Any]]:
        """
        Get a specific preprocessed question by ID

        Args:
            question_id: ID of the question

        Returns:
            Question data or None if not found
        """
        if not self.db_pool:
            raise RuntimeError("Database pool not initialized")

        async with self.db_pool.acquire() as conn:
            query = """
                SELECT * FROM prediction.preprocessed_questions
                WHERE id = $1
            """

            row = await conn.fetchrow(query, question_id)

            if not row:
                return None

            return {
                'id': row['id'],
                'source_question_id': row['source_question_id'],
                'source_type': row['source_type'],
                'project_id': row['project_id'],
                'original_question': row['original_question'],
                'original_sql': row['original_sql'],
                'suggested_prediction_question': row['suggested_prediction_question'],
                'data_analysis': json.loads(row['data_analysis']) if row['data_analysis'] else {},
                'prediction_config': json.loads(row['prediction_config']) if row['prediction_config'] else {},
                'confidence_score': float(row['confidence_score']),
                'status': row['status'],
                'created_at': row['created_at'].isoformat() if row['created_at'] else None,
                'updated_at': row['updated_at'].isoformat() if row['updated_at'] else None,
                'processed_at': row['processed_at'].isoformat() if row['processed_at'] else None
            }


# Global instance
question_processor = QuestionProcessor()