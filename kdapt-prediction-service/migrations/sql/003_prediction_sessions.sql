-- =====================================================
-- KDAPT Prediction Service Migration 003
-- Prediction Sessions Table
-- =====================================================
--
-- Purpose: Create main prediction_sessions table for tracking data sessions
-- Dependencies: 002_functions_triggers.sql
--

-- Create prediction_sessions table
CREATE TABLE IF NOT EXISTS public.prediction_sessions (
    -- Primary key
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Session metadata
    session_name VARCHAR(255) NOT NULL,
    session_type VARCHAR(20) NOT NULL,

    -- File upload metadata (optional)
    original_filename VARCHAR(255),
    file_size_bytes BIGINT,
    file_mime_type VARCHAR(100),

    -- Session status
    status VARCHAR(20) DEFAULT 'processing',

    -- WrenAI integration (links to karya-internal database)
    source_wren_query_id UUID,
    source_asking_task_id INTEGER,
    source_thread_response_id INTEGER,

    -- Data characteristics
    data_summary JSONB DEFAULT '{}',
    row_count INTEGER,
    column_count INTEGER,
    date_column_indices INTEGER[],
    predictable_column_indices INTEGER[],
    data_characteristics JSONB DEFAULT '{}',
    processing_metadata JSONB DEFAULT '{}',
    sample_data JSONB,

    -- Prediction tracking
    prediction_count INTEGER DEFAULT 0,

    -- Lifecycle timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE,

    -- Management flags
    mark_for_delete BOOLEAN DEFAULT FALSE,

    -- Constraints
    CONSTRAINT check_session_type CHECK (
        session_type IN ('file_upload', 'question_derived', 'manual')
    ),
    CONSTRAINT check_status CHECK (
        status IN ('uploading', 'processing', 'ready', 'analyzing', 'completed', 'error')
    )
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_prediction_sessions_task_id
    ON public.prediction_sessions(source_asking_task_id);

CREATE INDEX IF NOT EXISTS idx_prediction_sessions_thread_id
    ON public.prediction_sessions(source_thread_response_id);

CREATE INDEX IF NOT EXISTS idx_sessions_asking_task
    ON public.prediction_sessions(source_asking_task_id);

CREATE INDEX IF NOT EXISTS idx_sessions_created
    ON public.prediction_sessions(created_at);

CREATE INDEX IF NOT EXISTS idx_sessions_thread_response
    ON public.prediction_sessions(source_thread_response_id);

CREATE INDEX IF NOT EXISTS idx_sessions_type_status
    ON public.prediction_sessions(session_type, status);

-- Create trigger for updating updated_at timestamp
DROP TRIGGER IF EXISTS update_prediction_sessions_updated_at ON public.prediction_sessions;
CREATE TRIGGER update_prediction_sessions_updated_at
    BEFORE UPDATE ON public.prediction_sessions
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- Add comments for documentation
COMMENT ON TABLE public.prediction_sessions IS
'Main table for tracking prediction data sessions from various sources (file uploads, WrenAI queries, manual)';

COMMENT ON COLUMN public.prediction_sessions.session_id IS
'Unique identifier for the prediction session (UUID)';

COMMENT ON COLUMN public.prediction_sessions.session_type IS
'Type of session: file_upload, question_derived (from WrenAI), or manual';

COMMENT ON COLUMN public.prediction_sessions.status IS
'Current status of the session: uploading, processing, ready, analyzing, completed, error';

COMMENT ON COLUMN public.prediction_sessions.source_asking_task_id IS
'Foreign key reference to karya-internal.asking_task.id for WrenAI integration';

COMMENT ON COLUMN public.prediction_sessions.source_thread_response_id IS
'Foreign key reference to karya-internal.thread_response.id for WrenAI integration';

COMMENT ON COLUMN public.prediction_sessions.data_summary IS
'JSONB containing SQL query, column information, and data characteristics';

COMMENT ON COLUMN public.prediction_sessions.sample_data IS
'JSONB containing first few rows of data for preview purposes';

COMMENT ON COLUMN public.prediction_sessions.prediction_count IS
'Number of predictions that have been run for this session';

-- Record this migration
INSERT INTO public.migration_history (migration_name, notes)
VALUES ('003_prediction_sessions', 'Created prediction_sessions table with indexes and triggers')
ON CONFLICT (migration_name) DO NOTHING;