-- =====================================================
-- KDAPT Prediction Service Migration 008
-- Session Data Storage Table
-- =====================================================
--
-- Purpose: Create session_data table for storing actual dataset information
-- Dependencies: 003_prediction_sessions.sql
--
-- This table stores the actual data or references to data files for each session,
-- enabling persistence of session data across container restarts.
--

-- Create session_data table
CREATE TABLE IF NOT EXISTS public.session_data (
    -- Primary key - session_id is the primary identifier
    session_id UUID PRIMARY KEY REFERENCES public.prediction_sessions(session_id) ON DELETE CASCADE,

    -- Data storage
    data_json TEXT NOT NULL,        -- File reference path or inline data
    data_hash VARCHAR(255),         -- MD5 hash for deduplication
    original_columns JSONB,         -- Array of original column names

    -- Data metrics
    row_count INTEGER,               -- Number of rows in dataset
    column_count INTEGER,            -- Number of columns in dataset
    data_sample JSONB,              -- Sample rows for preview (first 100 rows)
    data_statistics JSONB,          -- Statistical summary of the data
    storage_type VARCHAR(50),       -- 'file_reference' or 'inline'

    -- Access tracking
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_accessed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    access_count INTEGER DEFAULT 0,

    -- Constraints
    CONSTRAINT check_storage_type CHECK (
        storage_type IN ('file_reference', 'inline', 'database', 'external')
    )
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_session_data_created
    ON public.session_data(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_session_data_accessed
    ON public.session_data(last_accessed_at DESC);

CREATE INDEX IF NOT EXISTS idx_session_data_hash
    ON public.session_data(data_hash);

-- Create function to update last_accessed_at and increment access_count
CREATE OR REPLACE FUNCTION update_session_data_access()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_accessed_at = CURRENT_TIMESTAMP;
    NEW.access_count = COALESCE(OLD.access_count, 0) + 1;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger for access tracking on SELECT (via UPDATE trigger workaround)
-- Note: In practice, you'd call an UPDATE when accessing the data
DROP TRIGGER IF EXISTS update_session_data_access_trigger ON public.session_data;
CREATE TRIGGER update_session_data_access_trigger
    BEFORE UPDATE OF last_accessed_at ON public.session_data
    FOR EACH ROW
    EXECUTE FUNCTION update_session_data_access();

-- Add comments for documentation
COMMENT ON TABLE public.session_data IS
'Stores actual dataset information or file references for prediction sessions';

COMMENT ON COLUMN public.session_data.session_id IS
'Foreign key reference to prediction_sessions table';

COMMENT ON COLUMN public.session_data.data_json IS
'JSON containing file path reference or inline data storage';

COMMENT ON COLUMN public.session_data.data_hash IS
'MD5 hash of the data for deduplication and integrity checking';

COMMENT ON COLUMN public.session_data.original_columns IS
'JSONB array containing the original column names from the dataset';

COMMENT ON COLUMN public.session_data.row_count IS
'Total number of rows in the dataset';

COMMENT ON COLUMN public.session_data.column_count IS
'Total number of columns in the dataset';

COMMENT ON COLUMN public.session_data.data_sample IS
'JSONB containing first 100 rows of data for preview purposes';

COMMENT ON COLUMN public.session_data.data_statistics IS
'JSONB containing statistical summary (mean, median, nulls, etc.)';

COMMENT ON COLUMN public.session_data.storage_type IS
'Type of storage: file_reference, inline, database, or external';

COMMENT ON COLUMN public.session_data.access_count IS
'Number of times this data has been accessed';

-- Record this migration (if migration_history table exists)
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_name = 'migration_history'
    ) THEN
        INSERT INTO public.migration_history (migration_name, notes)
        VALUES ('008_add_session_data_table', 'Created session_data table for storing dataset information and file references')
        ON CONFLICT (migration_name) DO NOTHING;
    END IF;
END $$;