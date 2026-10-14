-- Rollback Migration 004: Remove prediction tables from karya-internal
-- This removes the prediction tables that were consolidated into karya-internal

-- Remove triggers
DROP TRIGGER IF EXISTS update_prediction_jobs_updated_at ON prediction_jobs;
DROP TRIGGER IF EXISTS update_prediction_sessions_updated_at ON prediction_sessions;

-- Remove trigger functions
DROP FUNCTION IF EXISTS update_prediction_jobs_updated_at();
DROP FUNCTION IF EXISTS update_prediction_sessions_updated_at();

-- Remove indexes
DROP INDEX IF EXISTS idx_prediction_jobs_prediction_id;
DROP INDEX IF EXISTS idx_prediction_jobs_status;
DROP INDEX IF EXISTS idx_prediction_jobs_session_id;
DROP INDEX IF EXISTS idx_prediction_sessions_task_id;
DROP INDEX IF EXISTS idx_prediction_sessions_thread_id;

-- Remove tables (in reverse order due to foreign keys)
DROP TABLE IF EXISTS prediction_jobs;
DROP TABLE IF EXISTS prediction_sessions;
DROP TABLE IF EXISTS kdapt_migration_history;

-- Remove migration record would be handled by the migration system