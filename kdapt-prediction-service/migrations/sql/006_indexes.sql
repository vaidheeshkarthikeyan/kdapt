-- =====================================================
-- KDAPT Prediction Service Migration 006
-- Performance Indexes
-- =====================================================
--
-- Purpose: Create additional indexes for query optimization
-- Dependencies: 005_prediction_model_results.sql
--
-- Note: Some indexes may already exist from table creation
-- Using IF NOT EXISTS to ensure idempotency
--

-- =====================================================
-- Indexes for prediction_sessions
-- =====================================================

-- Composite indexes for common queries
CREATE INDEX IF NOT EXISTS idx_sessions_status_created
    ON public.prediction_sessions(status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_sessions_type_created
    ON public.prediction_sessions(session_type, created_at DESC);

-- Index for cleanup operations
CREATE INDEX IF NOT EXISTS idx_sessions_mark_delete_expires
    ON public.prediction_sessions(mark_for_delete, expires_at)
    WHERE mark_for_delete = TRUE;

-- Partial index for active sessions
CREATE INDEX IF NOT EXISTS idx_sessions_active
    ON public.prediction_sessions(session_id, status)
    WHERE status IN ('ready', 'analyzing', 'completed');

-- =====================================================
-- Indexes for prediction_jobs
-- =====================================================

-- Composite indexes for job queries
CREATE INDEX IF NOT EXISTS idx_jobs_session_status
    ON public.prediction_jobs(session_id, status);

CREATE INDEX IF NOT EXISTS idx_jobs_status_created
    ON public.prediction_jobs(status, created_at DESC);

-- Index for target column analysis
CREATE INDEX IF NOT EXISTS idx_jobs_target_column
    ON public.prediction_jobs(target_column);

-- Partial index for active jobs
CREATE INDEX IF NOT EXISTS idx_jobs_active
    ON public.prediction_jobs(job_id, status, progress_percentage)
    WHERE status IN ('running', 'queued', 'created');

-- Partial index for failed jobs
CREATE INDEX IF NOT EXISTS idx_jobs_failed
    ON public.prediction_jobs(job_id, failed_at, error_message)
    WHERE status = 'failed';

-- =====================================================
-- Indexes for prediction_model_results
-- =====================================================

-- Composite indexes for result queries
CREATE INDEX IF NOT EXISTS idx_model_results_job_status
    ON public.prediction_model_results(job_id, status);

CREATE INDEX IF NOT EXISTS idx_model_results_session_model
    ON public.prediction_model_results(session_id, model_name);

-- Index for confidence-based sorting
CREATE INDEX IF NOT EXISTS idx_model_results_confidence
    ON public.prediction_model_results(confidence_score DESC, execution_time_ms ASC);

-- Partial index for successful models
CREATE INDEX IF NOT EXISTS idx_model_results_successful
    ON public.prediction_model_results(job_id, model_name, confidence_score)
    WHERE status = 'completed' AND fallback_used = FALSE;

-- Index for error analysis
CREATE INDEX IF NOT EXISTS idx_model_results_errors
    ON public.prediction_model_results(model_name, error_message)
    WHERE status = 'failed';

-- =====================================================
-- Indexes for migration_history
-- =====================================================

CREATE INDEX IF NOT EXISTS idx_migration_history_checksum
    ON public.migration_history(checksum)
    WHERE checksum IS NOT NULL;

-- =====================================================
-- Statistics update for query planner
-- =====================================================

-- Analyze tables to update statistics for query planner
ANALYZE public.prediction_sessions;
ANALYZE public.prediction_jobs;
ANALYZE public.prediction_model_results;
ANALYZE public.migration_history;

-- Add comments for documentation
COMMENT ON INDEX idx_sessions_active IS
'Optimizes queries for active prediction sessions';

COMMENT ON INDEX idx_jobs_active IS
'Optimizes queries for monitoring active prediction jobs';

COMMENT ON INDEX idx_model_results_successful IS
'Optimizes queries for successful model results with high confidence';

-- Record this migration
INSERT INTO public.migration_history (migration_name, notes)
VALUES ('006_indexes', 'Created performance indexes and updated table statistics')
ON CONFLICT (migration_name) DO NOTHING;