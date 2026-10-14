import hashlib
import json
import uuid
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from sqlalchemy import text
import pandas as pd

from .database import db_manager, wren_db_manager
from ..logger import logger

# Data storage directory - use local data directory
DATA_STORAGE_DIR = Path("data/sessions")
DATA_STORAGE_DIR.mkdir(parents=True, exist_ok=True)


class SessionManager:
    """Manages prediction sessions and their persistence"""

    def __init__(self):
        self.in_memory_sessions = {}  # Fallback for when database is not available

    async def create_session(
        self,
        session_name: str,
        session_type: str = "file_upload",
        original_filename: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        file_mime_type: Optional[str] = None,
        data_info: Optional[Dict] = None,
        sample_data: Optional[List[Dict]] = None,
        source_wren_query_id: Optional[str] = None,
        source_asking_task_id: Optional[int] = None,
        source_thread_response_id: Optional[int] = None,
        row_count: Optional[int] = None,
        column_count: Optional[int] = None,
        columns: Optional[List[str]] = None,
    ) -> str:
        """
        Create a new prediction session

        Args:
            session_name: Human-readable name for the session
            session_type: Type of session ('file_upload', 'question_derived', 'manual')
            original_filename: Original filename if from file upload
            file_size_bytes: File size in bytes
            file_mime_type: MIME type of uploaded file
            data_info: Data characteristics and metadata
            sample_data: Sample rows for preview
            source_wren_query_id: WrenAI query_id if session derived from WrenAI question
            source_asking_task_id: WrenAI asking_task.id if session derived from WrenAI question
            source_thread_response_id: WrenAI thread_response.id if session derived from WrenAI question
            row_count: Total number of rows in the dataset
            column_count: Total number of columns in the dataset
            columns: List of column names

        Returns:
            session_id: Unique identifier for the session
        """
        logger.info(f"🎯 session_manager.create_session() called with asking_task_id={source_asking_task_id}, thread_response_id={source_thread_response_id}")
        session_id = str(uuid.uuid4())

        try:
            # Prepare session data with enhanced metadata
            session_data = {
                'session_id': session_id,
                'session_name': session_name,
                'session_type': session_type,
                'original_filename': original_filename,
                'file_size_bytes': file_size_bytes,
                'file_mime_type': file_mime_type,
                'status': 'ready',
                'source_wren_query_id': source_wren_query_id,
                'source_asking_task_id': source_asking_task_id,
                'source_thread_response_id': source_thread_response_id,
                'created_at': datetime.utcnow(),
                'updated_at': datetime.utcnow(),
                'expires_at': datetime.utcnow() + timedelta(days=30),  # 30 day expiry
                'mark_for_delete': False,
            }

            # Add data characteristics - use directly passed parameters or fall back to data_info
            actual_row_count = row_count if row_count is not None else (data_info.get('rows', 0) if data_info else 0)
            actual_column_count = column_count if column_count is not None else (data_info.get('columns', 0) if data_info else 0)
            actual_columns = columns or (data_info.get('column_names', []) if data_info else [])

            # Analyze column types and indices for enhanced metadata
            date_columns = data_info.get('date_columns', []) if data_info else []
            numeric_columns = data_info.get('numeric_columns', []) if data_info else []

            # Calculate column indices for enhanced metadata
            date_column_indices = [i for i, col in enumerate(actual_columns) if col in date_columns]
            predictable_column_indices = [i for i, col in enumerate(actual_columns) if col in numeric_columns]

            session_data.update({
                'row_count': actual_row_count,
                'column_count': actual_column_count,
                'data_summary': data_info or {},
                'date_column_indices': date_column_indices,
                'predictable_column_indices': predictable_column_indices,
                    'data_characteristics': {
                        'column_names': actual_columns,
                        'column_types': data_info.get('column_types', {}) if data_info else {},
                        'date_columns': date_columns,
                        'numeric_columns': numeric_columns,
                        'categorical_columns': data_info.get('categorical_columns', []) if data_info else [],
                        'missing_value_info': data_info.get('missing_values', {}) if data_info else {},
                        'data_quality_score': data_info.get('quality_score', None) if data_info else None,
                    },
                    'processing_metadata': {
                        'derived_from': session_type,
                        'wren_linkage': {
                            'query_id': source_wren_query_id,
                            'asking_task_id': source_asking_task_id,
                            'thread_response_id': source_thread_response_id,
                        } if source_wren_query_id else None,
                        'processing_timestamp': datetime.utcnow(),
                        'data_source_info': data_info.get('source_info', {}),
                    }
                })

            # Try to save to database
            if self._save_session_to_db(session_data, sample_data):
                logger.info(f"Session {session_id} created and saved to database")
            else:
                # Fallback to in-memory storage
                self.in_memory_sessions[session_id] = {
                    **session_data,
                    'sample_data': sample_data
                }
                logger.warning(f"Session {session_id} created in memory (database unavailable)")

            return session_id

        except Exception as e:
            logger.error(f"Error creating session: {e}")
            raise

    async def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session by ID"""
        try:
            # Try to get from database first - using synchronous connection to avoid array issues
            if db_manager.engine:
                query = """
                    SELECT
                        us.session_id,
                        us.session_name,
                        us.session_type,
                        us.status,
                        us.original_filename,
                        us.row_count,
                        us.column_count,
                        us.source_asking_task_id,
                        us.source_thread_response_id,
                        us.data_summary,
                        us.sample_data,
                        us.created_at,
                        us.updated_at
                    FROM public.prediction_sessions us
                    WHERE us.session_id = :session_id
                """

                with db_manager.engine.connect() as conn:
                    result = conn.execute(text(query), {'session_id': session_id})
                    row = result.fetchone()
                    if row:
                        return self._row_to_dict(row)

            # Fallback to in-memory
            return self.in_memory_sessions.get(session_id)

        except Exception as e:
            logger.error(f"Error getting session {session_id}: {e}")
            return self.in_memory_sessions.get(session_id)

    async def list_sessions(
        self,
        limit: int = 50,
        offset: int = 0,
        session_type: Optional[str] = None,
        search: Optional[str] = None
    ) -> List[Dict]:
        """List sessions with optional filtering"""
        try:
            # Use synchronous connection to avoid array handling issues
            if db_manager.engine:
                # Build query conditions
                conditions = []
                params = {}

                if session_type:
                    conditions.append("us.session_type = :session_type")
                    params['session_type'] = session_type

                if search:
                    conditions.append("""
                        (us.session_name ILIKE :search1
                         OR us.original_filename ILIKE :search2)
                    """)
                    search_param = f"%{search}%"
                    params['search1'] = search_param
                    params['search2'] = search_param

                where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
                params.update({'limit': limit, 'offset': offset})

                query = f"""
                    SELECT
                        us.session_id,
                        us.session_name,
                        us.session_type,
                        us.status,
                        us.original_filename,
                        us.row_count,
                        us.column_count,
                        us.source_asking_task_id,
                        us.source_thread_response_id,
                        us.data_summary,
                        us.sample_data,
                        us.created_at,
                        us.updated_at,
                        COUNT(pj.job_id) as prediction_count
                    FROM public.prediction_sessions us
                    LEFT JOIN public.prediction_jobs pj ON us.session_id = pj.session_id
                    {where_clause}
                    GROUP BY us.session_id, us.session_name, us.session_type, us.status,
                             us.original_filename, us.row_count, us.column_count,
                             us.source_asking_task_id, us.source_thread_response_id,
                             us.data_summary, us.sample_data, us.created_at, us.updated_at
                    ORDER BY us.created_at DESC
                    LIMIT :limit OFFSET :offset
                """

                with db_manager.engine.connect() as conn:
                    result = conn.execute(text(query), params)
                    sessions = []
                    for row in result.fetchall():
                        sessions.append(self._row_to_dict(row))
                    return sessions

            # Fallback to in-memory
            sessions = list(self.in_memory_sessions.values())

            # Apply filters
            if session_type:
                sessions = [s for s in sessions if s.get('session_type') == session_type]

            if search:
                search_lower = search.lower()
                sessions = [s for s in sessions
                          if search_lower in s.get('session_name', '').lower() or
                             search_lower in s.get('original_filename', '').lower()]

            # Sort by created_at desc and apply pagination
            def get_sort_key(session):
                created_at = session.get('created_at', datetime.min)
                if isinstance(created_at, str):
                    try:
                        return datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    except:
                        return datetime.min
                elif isinstance(created_at, datetime):
                    return created_at
                else:
                    return datetime.min

            try:
                sessions.sort(key=get_sort_key, reverse=True)
            except Exception as e:
                logger.error(f"Error sorting sessions: {e}")
                # Return sessions without sorting if comparison fails
                pass
            return sessions[offset:offset + limit]

        except Exception as e:
            logger.error(f"Error listing sessions: {e}")
            # Return in-memory sessions as fallback
            sessions = list(self.in_memory_sessions.values())
            try:
                sessions.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)
            except Exception:
                # If sorting fails, return unsorted
                pass
            return sessions[offset:offset + limit]

    async def update_session(self, session_id: str, updates: Dict) -> bool:
        """Update session metadata"""
        try:
            updates['updated_at'] = datetime.utcnow()

            # Try database first
            if db_manager.async_engine:
                set_clauses = []
                query_params = []

                for key, value in updates.items():
                    if key != 'session_id':
                        set_clauses.append(f"{key} = %s")
                        query_params.append(value)

                if set_clauses:
                    query_params.append(session_id)
                    query = f"""
                        UPDATE public.prediction_sessions
                        SET {', '.join(set_clauses)}
                        WHERE session_id = %s
                    """

                    async with db_manager.async_engine.begin() as conn:
                        await conn.execute(text(query), query_params)
                    return True

            # Fallback to in-memory
            if session_id in self.in_memory_sessions:
                self.in_memory_sessions[session_id].update(updates)
                return True

            return False

        except Exception as e:
            logger.error(f"Error updating session {session_id}: {e}")
            return False

    async def delete_session(self, session_id: str) -> bool:
        """Delete session and all associated data"""
        try:
            # Try database first
            if db_manager.async_engine:
                query = "DELETE FROM public.prediction_sessions WHERE session_id = %s"
                async with db_manager.async_engine.begin() as conn:
                    await conn.execute(text(query), (session_id,))

            # Also remove from in-memory
            self.in_memory_sessions.pop(session_id, None)

            logger.info(f"Session {session_id} deleted")
            return True

        except Exception as e:
            logger.error(f"Error deleting session {session_id}: {e}")
            return False

    async def get_session_data(self, session_id: str) -> Optional[List[Dict]]:
        """Get the actual data for a session"""
        try:
            # First, try to get session info to get column names for format validation
            session_info = await self.get_session(session_id)
            columns = []
            if session_info:
                data_characteristics = session_info.get('data_characteristics', {})
                if isinstance(data_characteristics, str):
                    data_characteristics = json.loads(data_characteristics)
                columns = data_characteristics.get('column_names', [])

            # Try session_data table first (file reference approach)
            if db_manager.engine:
                query = "SELECT data_json FROM session_data WHERE session_id = :session_id"
                with db_manager.engine.connect() as conn:
                    result = conn.execute(text(query), {'session_id': session_id})
                    row = result.fetchone()
                    if row:
                        data_json = row[0]
                        if isinstance(data_json, str):
                            data_json = json.loads(data_json)

                        # Check if it's a file reference
                        if isinstance(data_json, dict) and data_json.get("type") == "file_reference":
                            file_path = Path(data_json.get("file_path"))
                            if file_path.exists():
                                with open(file_path, 'r') as f:
                                    raw_data = json.load(f)
                                    return self._ensure_dict_format(raw_data, columns)
                        else:
                            # Legacy direct JSON storage
                            raw_data = data_json if isinstance(data_json, list) else []
                            return self._ensure_dict_format(raw_data, columns)

                # If no session_data entry, try main session table sample_data
                query = "SELECT sample_data FROM public.prediction_sessions WHERE session_id = :session_id"
                with db_manager.engine.connect() as conn:
                    result = conn.execute(text(query), {'session_id': session_id})
                    row = result.fetchone()
                    if row and row[0]:
                        sample_data = row[0]
                        if isinstance(sample_data, str):
                            sample_data = json.loads(sample_data)

                        # Ensure proper format with column names
                        formatted_data = self._ensure_dict_format(sample_data, columns)
                        if formatted_data:
                            logger.info(f"✅ Retrieved session data from main table: {len(formatted_data)} rows")
                            return formatted_data

            # Fallback to in-memory
            session = self.in_memory_sessions.get(session_id)
            if session:
                raw_data = session.get('sample_data', [])
                return self._ensure_dict_format(raw_data, columns)

            logger.warning(f"⚠️ No data found for session {session_id}")
            return None

        except Exception as e:
            logger.error(f"Error getting session data {session_id}: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return None

    def _save_session_to_db(self, session_data: Dict, sample_data: Optional[List[Dict]]) -> bool:
        """Save session to database using synchronous operations and file storage"""
        try:
            if not db_manager.engine:
                return False

            # Save sample data to file if provided
            data_file_path = None
            if sample_data:
                data_file_path = DATA_STORAGE_DIR / f"{session_data['session_id']}.json"
                with open(data_file_path, 'w') as f:
                    json.dump(sample_data, f, indent=2, default=str)
                logger.info(f"Saved session data to file: {data_file_path}")

            # Insert session record using synchronous connection - matching actual table schema
            session_query = """
                INSERT INTO public.prediction_sessions (
                    session_id, session_name, session_type, original_filename,
                    status, row_count, column_count,
                    data_summary, sample_data, created_at, updated_at,
                    source_asking_task_id, source_thread_response_id,
                    prediction_count
                ) VALUES (
                    :session_id, :session_name, :session_type, :original_filename,
                    :status, :row_count, :column_count,
                    :data_summary, :sample_data, :created_at, :updated_at,
                    :source_asking_task_id, :source_thread_response_id,
                    0
                )
            """

            session_params = {
                'session_id': session_data['session_id'],
                'session_name': session_data['session_name'],
                'session_type': session_data['session_type'],
                'original_filename': session_data.get('original_filename'),
                'status': session_data['status'],
                'row_count': session_data.get('row_count', 0),
                'column_count': session_data.get('column_count', 0),
                'data_summary': json.dumps(session_data.get('data_summary', {})),
                'sample_data': json.dumps(self._ensure_dict_format(sample_data, session_data.get('data_characteristics', {}).get('column_names', [])) if sample_data else [], default=str),
                'created_at': session_data['created_at'],
                'updated_at': session_data['updated_at'],
                'source_asking_task_id': session_data.get('source_asking_task_id'),
                'source_thread_response_id': session_data.get('source_thread_response_id'),
            }

            with db_manager.engine.connect() as conn:
                conn.execute(text(session_query), session_params)
                conn.commit()

                # Insert enhanced session data record if data was saved
                if data_file_path and sample_data:
                    data_hash = hashlib.md5(json.dumps(sample_data, sort_keys=True).encode()).hexdigest()

                    # Calculate data statistics
                    data_stats = self._calculate_data_statistics(sample_data, session_data.get('data_characteristics', {}))
                    sample_size = min(len(sample_data), 100)  # Store first 100 rows as sample

                    data_query = """
                        INSERT INTO session_data (
                            session_id, data_json, data_hash, original_columns, created_at,
                            row_count, column_count, data_sample, data_statistics, storage_type,
                            last_accessed_at, access_count
                        ) VALUES (:session_id, :data_json, :data_hash, :original_columns, :created_at,
                            :row_count, :column_count, :data_sample, :data_statistics, :storage_type,
                            :last_accessed_at, :access_count)
                    """

                    data_params = {
                        'session_id': session_data['session_id'],
                        'data_json': json.dumps({"file_path": str(data_file_path), "type": "file_reference"}),
                        'data_hash': data_hash,
                        'original_columns': json.dumps(session_data.get('data_characteristics', {}).get('column_names', []) or []),
                        'created_at': datetime.utcnow(),
                        'row_count': len(sample_data),
                        'column_count': session_data.get('column_count', 0),
                        'data_sample': json.dumps(sample_data[:sample_size]),  # Store sample for preview
                        'data_statistics': json.dumps(data_stats),
                        'storage_type': 'file_reference',
                        'last_accessed_at': datetime.utcnow(),
                        'access_count': 0,
                    }

                    conn.execute(text(data_query), data_params)
                    conn.commit()

            return True

        except Exception as e:
            logger.error(f"Error saving session to database: {e}")
            return False

    def _row_to_dict(self, row) -> Dict:
        """Convert database row to dictionary"""
        if hasattr(row, '_mapping'):
            return dict(row._mapping)
        else:
            # Fallback for older SQLAlchemy versions
            return {col: getattr(row, col) for col in row.keys()}

    def _ensure_dict_format(self, data: List, columns: List[str] = None) -> List[Dict]:
        """Ensure data is in dictionary format with column names preserved"""
        if not data:
            return []

        try:
            # Check if first row is already in dict format
            first_row = data[0]
            if isinstance(first_row, dict):
                # Already in correct format, just validate
                return data

            # Convert from list-of-lists to list-of-dicts
            if isinstance(first_row, (list, tuple)) and columns:
                logger.info(f"🔄 Converting list-of-lists data to dict format using columns: {columns}")
                converted_data = []
                for row in data:
                    if len(row) == len(columns):
                        row_dict = {columns[i]: row[i] for i in range(len(columns))}
                        converted_data.append(row_dict)
                    else:
                        logger.warning(f"⚠️ Row length {len(row)} doesn't match column count {len(columns)}")
                return converted_data

            # If no columns provided and data is list-of-lists, generate generic column names
            if isinstance(first_row, (list, tuple)):
                logger.warning("⚠️ Converting list-of-lists without column names, using generic names")
                num_cols = len(first_row)
                generic_columns = [f"column_{i}" for i in range(num_cols)]
                converted_data = []
                for row in data:
                    row_dict = {generic_columns[i]: row[i] for i in range(min(len(row), num_cols))}
                    converted_data.append(row_dict)
                return converted_data

        except Exception as e:
            logger.error(f"❌ Error converting data format: {e}")

        # Return original data if conversion fails
        return data

    def _calculate_data_statistics(self, sample_data: List[Dict], data_characteristics: Dict) -> Dict:
        """Calculate basic statistics for the dataset"""
        if not sample_data:
            return {}

        try:
            # Convert to DataFrame for easier analysis
            import pandas as pd
            df = pd.DataFrame(sample_data)

            stats = {
                'total_rows': len(sample_data),
                'total_columns': len(df.columns),
                'column_stats': {},
                'missing_value_summary': {},
                'data_types_summary': {},
            }

            # Calculate per-column statistics
            for col in df.columns:
                col_data = df[col].dropna()
                if len(col_data) == 0:
                    continue

                col_stats = {
                    'non_null_count': len(col_data),
                    'null_count': len(df[col]) - len(col_data),
                    'null_percentage': ((len(df[col]) - len(col_data)) / len(df[col])) * 100,
                }

                # Type-specific statistics
                if pd.api.types.is_numeric_dtype(col_data):
                    col_stats.update({
                        'data_type': 'numeric',
                        'min': float(col_data.min()) if not col_data.empty else None,
                        'max': float(col_data.max()) if not col_data.empty else None,
                        'mean': float(col_data.mean()) if not col_data.empty else None,
                        'std': float(col_data.std()) if not col_data.empty else None,
                    })
                elif pd.api.types.is_datetime64_any_dtype(col_data):
                    col_stats.update({
                        'data_type': 'datetime',
                        'min_date': str(col_data.min()) if not col_data.empty else None,
                        'max_date': str(col_data.max()) if not col_data.empty else None,
                    })
                else:
                    col_stats.update({
                        'data_type': 'categorical',
                        'unique_values': int(col_data.nunique()),
                        'most_frequent': str(col_data.mode().iloc[0]) if not col_data.mode().empty else None,
                    })

                stats['column_stats'][col] = col_stats

            return stats

        except Exception as e:
            logger.warning(f"Error calculating data statistics: {e}")
            return {
                'total_rows': len(sample_data),
                'total_columns': len(sample_data[0]) if sample_data else 0,
                'error': str(e)
            }

    async def create_prediction_job(
        self,
        session_id: str,
        model_type: str,
        target_column: str,
        date_column: Optional[str] = None,
        periods: int = 30,
        frequency: str = 'daily',
        status: str = 'created',
        configuration: Optional[Dict] = None
    ) -> str:
        """Create a new prediction job in the database"""
        job_id = str(uuid.uuid4())

        try:
            # Try to save to database
            if db_manager.engine:
                job_data = {
                    'job_id': job_id,
                    'session_id': session_id,
                    'model_type': model_type,
                    'target_column': target_column,
                    'date_column': date_column,
                    'periods': periods,
                    'frequency': frequency,
                    'status': status,
                    'configuration': json.dumps(configuration or {}),
                    'created_at': datetime.utcnow(),
                    'updated_at': datetime.utcnow()
                }

                query = """
                    INSERT INTO public.prediction_jobs (
                        job_id, session_id, model_type, target_column, date_column,
                        forecast_periods, forecast_frequency, status, model_parameters, created_at
                    ) VALUES (
                        :job_id, :session_id, :model_type, :target_column, :date_column,
                        :periods, :frequency, :status, :configuration, :created_at
                    )
                """

                with db_manager.engine.connect() as conn:
                    conn.execute(text(query), job_data)
                    conn.commit()

                logger.info(f"Prediction job {job_id} created in database")

            return job_id

        except Exception as e:
            logger.error(f"Error creating prediction job: {e}")
            raise

    async def update_prediction_job(
        self,
        job_id: str,
        updates: Dict
    ) -> bool:
        """Update prediction job in database"""
        try:
            updates['updated_at'] = datetime.utcnow()

            # Convert complex objects to JSON strings if needed
            if 'results' in updates:
                updates['prediction_results'] = json.dumps(updates['results'], default=str)
                del updates['results']  # Remove the old key
            if 'error_details' in updates:
                updates['error_details'] = json.dumps(updates['error_details'], default=str)

            # Try database first
            if db_manager.engine:
                set_clauses = []
                query_params = []

                for key, value in updates.items():
                    if key != 'job_id':
                        set_clauses.append(f"{key} = :{key}")
                        query_params.append((key, value))

                if set_clauses:
                    query = f"""
                        UPDATE prediction_jobs
                        SET {', '.join(set_clauses)}
                        WHERE job_id = :job_id
                    """

                    params = dict(query_params)
                    params['job_id'] = job_id

                    with db_manager.engine.connect() as conn:
                        result = conn.execute(text(query), params)
                        conn.commit()

                    if result.rowcount > 0:
                        logger.info(f"Prediction job {job_id} updated in database")
                        return True
                    else:
                        logger.warning(f"No prediction job found with ID {job_id}")
                        return False

            return False

        except Exception as e:
            logger.error(f"Error updating prediction job {job_id}: {e}")
            return False

    async def get_prediction_job(self, job_id: str) -> Optional[Dict]:
        """Get prediction job by ID"""
        try:
            if db_manager.engine:
                query = "SELECT * FROM prediction_jobs WHERE job_id = :job_id"

                with db_manager.engine.connect() as conn:
                    result = conn.execute(text(query), {'job_id': job_id})
                    row = result.fetchone()

                    if row:
                        job_data = self._row_to_dict(row)

                        # Parse JSON fields
                        if 'model_parameters' in job_data and job_data['model_parameters']:
                            try:
                                job_data['model_parameters'] = json.loads(job_data['model_parameters'])
                            except:
                                pass

                        if 'results' in job_data and job_data['results']:
                            try:
                                job_data['results'] = json.loads(job_data['results'])
                            except:
                                pass

                        # Extract prediction_id from model_parameters if available
                        if 'model_parameters' in job_data and isinstance(job_data['model_parameters'], dict):
                            prediction_id = job_data['model_parameters'].get('prediction_id')
                            if prediction_id:
                                job_data['prediction_id'] = prediction_id

                        return job_data

            return None

        except Exception as e:
            logger.error(f"Error getting prediction job {job_id}: {e}")
            return None

    async def list_prediction_jobs(
        self,
        session_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict]:
        """List prediction jobs with optional filtering"""
        try:
            if db_manager.engine:
                conditions = []
                params = {}

                if session_id:
                    conditions.append("session_id = :session_id")
                    params['session_id'] = session_id

                if status:
                    conditions.append("status = :status")
                    params['status'] = status

                where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
                params.update({'limit': limit, 'offset': offset})

                query = f"""
                    SELECT pj.*, ps.session_name
                    FROM prediction_jobs pj
                    LEFT JOIN prediction_sessions ps ON pj.session_id = ps.session_id
                    {where_clause}
                    ORDER BY pj.created_at DESC
                    LIMIT :limit OFFSET :offset
                """

                with db_manager.engine.connect() as conn:
                    result = conn.execute(text(query), params)
                    jobs = []

                    for row in result.fetchall():
                        job_data = self._row_to_dict(row)

                        # Parse JSON fields
                        if 'model_parameters' in job_data and job_data['model_parameters']:
                            try:
                                job_data['model_parameters'] = json.loads(job_data['model_parameters'])
                            except:
                                pass

                        if 'results' in job_data and job_data['results']:
                            try:
                                job_data['results'] = json.loads(job_data['results'])
                            except:
                                pass

                        # Extract prediction_id from model_parameters if available
                        if 'model_parameters' in job_data and isinstance(job_data['model_parameters'], dict):
                            prediction_id = job_data['model_parameters'].get('prediction_id')
                            if prediction_id:
                                job_data['prediction_id'] = prediction_id

                        jobs.append(job_data)

                    return jobs

            return []

        except Exception as e:
            logger.error(f"Error listing prediction jobs: {e}")
            return []


# Global session manager instance
session_manager = SessionManager()