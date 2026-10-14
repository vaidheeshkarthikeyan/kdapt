-- Enhanced Session Data Storage Schema
-- Adds extended metadata fields for robust session management
-- Database: kdapt_predictions

-- Connect to prediction database
\c kdapt_predictions;

-- ========================================
-- ENHANCED SESSION METADATA FIELDS
-- ========================================

-- Add extended metadata fields to prediction_sessions
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS date_column_indices INTEGER[];
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS predictable_column_indices INTEGER[];
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS mark_for_delete BOOLEAN DEFAULT FALSE;
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS delete_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS source_wren_query_id UUID;
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS source_asking_task_id INTEGER;
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS source_thread_response_id INTEGER;
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS data_characteristics JSONB;
ALTER TABLE prediction_sessions ADD COLUMN IF NOT EXISTS processing_metadata JSONB;

-- Add indexes for new fields
CREATE INDEX IF NOT EXISTS idx_sessions_wren_query_id ON prediction_sessions(source_wren_query_id);
CREATE INDEX IF NOT EXISTS idx_sessions_asking_task_id ON prediction_sessions(source_asking_task_id);
CREATE INDEX IF NOT EXISTS idx_sessions_mark_delete ON prediction_sessions(mark_for_delete, delete_at);

-- ========================================
-- ENHANCED SESSION DATA STORAGE
-- ========================================

-- Add enhanced fields to session_data table
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS row_count INTEGER;
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS column_count INTEGER;
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS data_sample JSONB; -- First N rows for preview
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS data_statistics JSONB; -- Column statistics
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS storage_type VARCHAR(20) DEFAULT 'json_direct'; -- 'json_direct', 'file_reference', 'compressed'
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS compression_ratio FLOAT;
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS last_accessed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE session_data ADD COLUMN IF NOT EXISTS access_count INTEGER DEFAULT 0;

-- Add missing columns to wren_question_analysis if not exist
ALTER TABLE wren_question_analysis ADD COLUMN IF NOT EXISTS asking_task_id INTEGER;
ALTER TABLE wren_question_analysis ADD COLUMN IF NOT EXISTS thread_response_id INTEGER;

-- ========================================
-- DATA LIFECYCLE MANAGEMENT
-- ========================================

-- Function to automatically mark old sessions for deletion
CREATE OR REPLACE FUNCTION mark_expired_sessions_for_deletion()
RETURNS INTEGER AS $$
DECLARE
    affected_count INTEGER;
BEGIN
    -- Mark sessions older than 30 days for deletion
    UPDATE prediction_sessions
    SET
        mark_for_delete = TRUE,
        delete_at = CURRENT_TIMESTAMP + INTERVAL '7 days',  -- Grace period
        updated_at = CURRENT_TIMESTAMP
    WHERE
        expires_at < CURRENT_TIMESTAMP
        AND mark_for_delete = FALSE;

    GET DIAGNOSTICS affected_count = ROW_COUNT;

    RETURN affected_count;
END;
$$ LANGUAGE plpgsql;

-- Function to clean up marked sessions
CREATE OR REPLACE FUNCTION cleanup_marked_sessions()
RETURNS INTEGER AS $$
DECLARE
    affected_count INTEGER;
BEGIN
    -- Delete sessions marked for deletion past their grace period
    DELETE FROM prediction_sessions
    WHERE
        mark_for_delete = TRUE
        AND delete_at IS NOT NULL
        AND delete_at < CURRENT_TIMESTAMP;

    GET DIAGNOSTICS affected_count = ROW_COUNT;

    RETURN affected_count;
END;
$$ LANGUAGE plpgsql;

-- Function to update session data access tracking
CREATE OR REPLACE FUNCTION update_session_data_access(session_uuid UUID)
RETURNS VOID AS $$
BEGIN
    UPDATE session_data
    SET
        last_accessed_at = CURRENT_TIMESTAMP,
        access_count = access_count + 1
    WHERE session_id = session_uuid;
END;
$$ LANGUAGE plpgsql;

-- ========================================
-- ENHANCED VIEWS
-- ========================================

-- Enhanced active sessions view with new metadata
DROP VIEW IF EXISTS active_sessions_summary;
CREATE VIEW active_sessions_summary AS
SELECT
    ps.session_id,
    ps.session_name,
    ps.session_type,
    ps.status,
    ps.row_count,
    ps.column_count,
    ps.original_filename,
    ps.source_question_id,
    ps.source_wren_query_id,
    ps.source_asking_task_id,
    ps.source_thread_response_id,
    ps.date_column_indices,
    ps.predictable_column_indices,
    ps.data_characteristics,
    ps.processing_metadata,
    ps.created_at,
    ps.updated_at,
    ps.expires_at,
    ps.mark_for_delete,
    ps.delete_at,
    -- Session data info
    sd.row_count as actual_row_count,
    sd.column_count as actual_column_count,
    sd.storage_type,
    sd.compression_ratio,
    sd.last_accessed_at,
    sd.access_count,
    -- Prediction job stats
    (SELECT COUNT(*) FROM prediction_jobs pj WHERE pj.session_id = ps.session_id) as prediction_job_count,
    (SELECT status FROM prediction_jobs pj WHERE pj.session_id = ps.session_id ORDER BY created_at DESC LIMIT 1) as latest_prediction_status,
    -- Question linkage
    wqa.prediction_potential,
    wqa.suggested_prediction_type,
    wqa.original_question
FROM prediction_sessions ps
LEFT JOIN session_data sd ON ps.session_id = sd.session_id
LEFT JOIN wren_question_analysis wqa ON ps.source_wren_query_id = wqa.wren_query_id
WHERE ps.status IN ('ready', 'analyzing', 'completed') AND ps.mark_for_delete = FALSE
ORDER BY ps.created_at DESC;

-- View for session data management insights
CREATE OR REPLACE VIEW session_data_insights AS
SELECT
    ps.session_id,
    ps.session_name,
    ps.session_type,
    ps.created_at,
    ps.expires_at,
    ps.mark_for_delete,
    ps.delete_at,
    sd.storage_type,
    sd.row_count,
    sd.column_count,
    sd.compression_ratio,
    sd.access_count,
    sd.last_accessed_at,
    -- Calculate storage efficiency
    CASE
        WHEN sd.compression_ratio IS NOT NULL
        THEN ROUND((1.0 - sd.compression_ratio) * 100, 2)
        ELSE NULL
    END as compression_percentage,
    -- Calculate days since last access
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - sd.last_accessed_at)) / 86400.0 as days_since_access,
    -- Calculate days until expiry
    EXTRACT(EPOCH FROM (ps.expires_at - CURRENT_TIMESTAMP)) / 86400.0 as days_until_expiry,
    -- Size estimation (rough)
    CASE
        WHEN sd.row_count IS NOT NULL AND sd.column_count IS NOT NULL
        THEN sd.row_count * sd.column_count * 50 -- Estimate 50 bytes per cell
        ELSE NULL
    END as estimated_size_bytes
FROM prediction_sessions ps
LEFT JOIN session_data sd ON ps.session_id = sd.session_id
ORDER BY ps.created_at DESC;

-- View for cleanup candidates
CREATE OR REPLACE VIEW cleanup_candidates AS
SELECT
    session_id,
    session_name,
    session_type,
    created_at,
    expires_at,
    mark_for_delete,
    delete_at,
    access_count,
    days_since_access,
    days_until_expiry,
    estimated_size_bytes,
    CASE
        WHEN mark_for_delete = TRUE AND delete_at < CURRENT_TIMESTAMP THEN 'ready_for_deletion'
        WHEN expires_at < CURRENT_TIMESTAMP THEN 'expired'
        WHEN days_since_access > 14 AND access_count < 3 THEN 'low_usage'
        WHEN estimated_size_bytes > 50000000 AND days_since_access > 7 THEN 'large_unused'
        ELSE 'active'
    END as cleanup_recommendation
FROM session_data_insights
WHERE mark_for_delete = TRUE OR expires_at < CURRENT_TIMESTAMP OR days_since_access > 14
ORDER BY
    CASE cleanup_recommendation
        WHEN 'ready_for_deletion' THEN 1
        WHEN 'expired' THEN 2
        WHEN 'large_unused' THEN 3
        WHEN 'low_usage' THEN 4
        ELSE 5
    END,
    estimated_size_bytes DESC NULLS LAST;

-- ========================================
-- DATA ACCESS HELPER FUNCTIONS
-- ========================================

-- Function to get session with enriched metadata
CREATE OR REPLACE FUNCTION get_session_with_metadata(session_uuid UUID)
RETURNS TABLE(
    session_data JSONB,
    data_preview JSONB,
    statistics JSONB,
    prediction_opportunities JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        -- Session metadata as JSON
        to_jsonb(ps.*) as session_data,
        -- Data preview
        sd.data_sample as data_preview,
        -- Statistics
        sd.data_statistics as statistics,
        -- Prediction opportunities from question analysis
        CASE
            WHEN wqa.analysis_id IS NOT NULL
            THEN jsonb_build_object(
                'potential', wqa.prediction_potential,
                'reasoning', wqa.prediction_reasoning,
                'suggested_type', wqa.suggested_prediction_type,
                'time_columns', wqa.time_columns,
                'numeric_columns', wqa.numeric_columns
            )
            ELSE NULL
        END as prediction_opportunities
    FROM prediction_sessions ps
    LEFT JOIN session_data sd ON ps.session_id = sd.session_id
    LEFT JOIN wren_question_analysis wqa ON ps.source_wren_query_id = wqa.wren_query_id
    WHERE ps.session_id = session_uuid;
END;
$$ LANGUAGE plpgsql;

-- ========================================
-- CONFIGURATION UPDATES
-- ========================================

-- Add new configuration for enhanced features
INSERT INTO service_config (config_key, config_value, config_description, is_system_config)
VALUES
    ('session_cleanup_enabled', 'true', 'Enable automatic session cleanup', true),
    ('session_cleanup_interval_hours', '24', 'Hours between cleanup runs', true),
    ('session_access_tracking', 'true', 'Track session data access for analytics', true),
    ('max_session_data_size_mb', '500', 'Maximum session data size in MB', true),
    ('data_compression_enabled', 'false', 'Enable data compression for large datasets', true),
    ('data_sample_row_count', '100', 'Number of rows to store as preview sample', true)
ON CONFLICT (config_key) DO UPDATE SET
    config_value = EXCLUDED.config_value,
    config_description = EXCLUDED.config_description,
    updated_at = CURRENT_TIMESTAMP;

-- ========================================
-- SUMMARY
-- ========================================

SELECT 'Enhanced session schema migration completed successfully!' as status;
SELECT
    COUNT(*) as total_sessions,
    COUNT(CASE WHEN mark_for_delete = TRUE THEN 1 END) as marked_for_deletion,
    COUNT(CASE WHEN expires_at < CURRENT_TIMESTAMP THEN 1 END) as expired_sessions
FROM prediction_sessions;

-- Show new columns added
SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_name = 'prediction_sessions'
  AND column_name IN (
    'date_column_indices', 'predictable_column_indices', 'mark_for_delete',
    'delete_at', 'source_wren_query_id', 'source_asking_task_id',
    'source_thread_response_id', 'data_characteristics', 'processing_metadata'
  )
ORDER BY column_name;