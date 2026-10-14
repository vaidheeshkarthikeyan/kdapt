-- =====================================================
-- KDAPT Prediction Service Migration 007
-- Helper Views
-- =====================================================
--
-- Purpose: Create views for simplified querying and reporting
-- Dependencies: 006_indexes.sql
--

-- =====================================================
-- View: active_prediction_sessions
-- Purpose: Shows active sessions with job statistics
-- =====================================================

CREATE OR REPLACE VIEW public.active_prediction_sessions AS
SELECT
    ps.session_id,
    ps.session_name,
    ps.session_type,
    ps.status,
    ps.row_count,
    ps.column_count,
    ps.original_filename,
    ps.source_asking_task_id,
    ps.source_thread_response_id,
    ps.created_at,
    ps.updated_at,
    -- Count prediction jobs for this session
    (SELECT COUNT(*)
     FROM public.prediction_jobs pj
     WHERE pj.session_id = ps.session_id) AS prediction_job_count,
    -- Latest prediction job status
    (SELECT status
     FROM public.prediction_jobs pj
     WHERE pj.session_id = ps.session_id
     ORDER BY created_at DESC
     LIMIT 1) AS latest_prediction_status,
    -- Latest job ID
    (SELECT job_id
     FROM public.prediction_jobs pj
     WHERE pj.session_id = ps.session_id
     ORDER BY created_at DESC
     LIMIT 1) AS latest_job_id,
    -- Completion percentage (average of all jobs)
    (SELECT AVG(progress_percentage)::INT
     FROM public.prediction_jobs pj
     WHERE pj.session_id = ps.session_id) AS avg_progress_percentage
FROM public.prediction_sessions ps
WHERE ps.status IN ('ready', 'analyzing', 'completed')
ORDER BY ps.created_at DESC;

-- =====================================================
-- View: prediction_model_results_detail
-- Purpose: Detailed view of model results with job context
-- =====================================================

-- Drop existing view if it exists to avoid column conflicts
DROP VIEW IF EXISTS public.prediction_model_results_detail;

CREATE VIEW public.prediction_model_results_detail AS
SELECT
    -- Model result fields
    mr.result_id,
    mr.job_id,
    mr.session_id,
    mr.model_name,
    mr.model_version,
    mr.model_parameters,
    mr.status,
    mr.execution_time_ms,
    mr.prediction_values,
    mr.prediction_dates,
    mr.confidence_intervals,
    mr.metrics,
    mr.confidence_score,
    mr.training_data_points,
    mr.data_frequency,
    mr.seasonality_detected,
    mr.trend_detected,
    mr.error_message,
    mr.fallback_used,
    mr.fallback_reason,
    mr.started_at,
    mr.completed_at,
    mr.created_at,
    mr.updated_at,
    -- Join job details
    pj.target_column,
    pj.date_column,
    pj.forecast_periods,
    pj.forecast_frequency,
    pj.status AS job_status,
    pj.created_at AS job_created_at,
    pj.created_by AS job_created_by,
    -- Join session details
    ps.session_name,
    ps.session_type,
    ps.row_count AS session_row_count,
    ps.column_count AS session_column_count
FROM public.prediction_model_results mr
JOIN public.prediction_jobs pj ON mr.job_id = pj.job_id
JOIN public.prediction_sessions ps ON mr.session_id = ps.session_id;

-- =====================================================
-- View: prediction_job_summary
-- Purpose: Summary statistics for prediction jobs
-- =====================================================

CREATE OR REPLACE VIEW public.prediction_job_summary AS
SELECT
    pj.job_id,
    pj.session_id,
    pj.model_type,
    pj.status,
    pj.target_column,
    pj.forecast_periods,
    pj.forecast_frequency,
    pj.created_at,
    pj.execution_time_ms,
    ps.session_name,
    ps.session_type,
    -- Count of model results
    (SELECT COUNT(*)
     FROM public.prediction_model_results mr
     WHERE mr.job_id = pj.job_id) AS total_models,
    -- Count of successful models
    (SELECT COUNT(*)
     FROM public.prediction_model_results mr
     WHERE mr.job_id = pj.job_id
     AND mr.status = 'completed') AS successful_models,
    -- Average confidence score
    (SELECT AVG(confidence_score)
     FROM public.prediction_model_results mr
     WHERE mr.job_id = pj.job_id
     AND mr.status = 'completed') AS avg_confidence_score,
    -- Best model by confidence
    (SELECT model_name
     FROM public.prediction_model_results mr
     WHERE mr.job_id = pj.job_id
     AND mr.status = 'completed'
     ORDER BY confidence_score DESC
     LIMIT 1) AS best_model,
    -- Best model confidence
    (SELECT confidence_score
     FROM public.prediction_model_results mr
     WHERE mr.job_id = pj.job_id
     AND mr.status = 'completed'
     ORDER BY confidence_score DESC
     LIMIT 1) AS best_model_confidence
FROM public.prediction_jobs pj
JOIN public.prediction_sessions ps ON pj.session_id = ps.session_id
ORDER BY pj.created_at DESC;

-- =====================================================
-- View: model_performance_stats
-- Purpose: Aggregated model performance statistics
-- =====================================================

CREATE OR REPLACE VIEW public.model_performance_stats AS
SELECT
    model_name,
    COUNT(*) AS total_executions,
    COUNT(*) FILTER (WHERE status = 'completed') AS successful_executions,
    COUNT(*) FILTER (WHERE status = 'failed') AS failed_executions,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status = 'completed') / NULLIF(COUNT(*), 0),
        2
    ) AS success_rate,
    AVG(confidence_score) FILTER (WHERE status = 'completed') AS avg_confidence,
    MIN(confidence_score) FILTER (WHERE status = 'completed') AS min_confidence,
    MAX(confidence_score) FILTER (WHERE status = 'completed') AS max_confidence,
    AVG(execution_time_ms) FILTER (WHERE status = 'completed') AS avg_execution_time_ms,
    COUNT(*) FILTER (WHERE fallback_used = TRUE) AS fallback_count,
    COUNT(DISTINCT session_id) AS unique_sessions
FROM public.prediction_model_results
GROUP BY model_name
ORDER BY success_rate DESC, avg_confidence DESC;

-- =====================================================
-- View: recent_predictions
-- Purpose: Recent prediction activity for monitoring
-- =====================================================

CREATE OR REPLACE VIEW public.recent_predictions AS
SELECT
    ps.session_name,
    ps.session_type,
    ps.status AS session_status,
    pj.job_id,
    pj.target_column,
    pj.forecast_periods,
    pj.status AS job_status,
    pj.created_at AS job_created,
    pj.execution_time_ms,
    COUNT(mr.result_id) AS models_run,
    STRING_AGG(
        CASE WHEN mr.status = 'completed'
        THEN mr.model_name || ' (' || ROUND(mr.confidence_score::numeric, 2) || ')'
        ELSE NULL END,
        ', ' ORDER BY mr.confidence_score DESC
    ) AS successful_models,
    STRING_AGG(
        CASE WHEN mr.status = 'failed'
        THEN mr.model_name
        ELSE NULL END,
        ', '
    ) AS failed_models
FROM public.prediction_sessions ps
JOIN public.prediction_jobs pj ON ps.session_id = pj.session_id
LEFT JOIN public.prediction_model_results mr ON pj.job_id = mr.job_id
WHERE pj.created_at > CURRENT_TIMESTAMP - INTERVAL '24 hours'
GROUP BY ps.session_name, ps.session_type, ps.status,
         pj.job_id, pj.target_column, pj.forecast_periods,
         pj.status, pj.created_at, pj.execution_time_ms
ORDER BY pj.created_at DESC
LIMIT 100;

-- Add comments for documentation
COMMENT ON VIEW public.active_prediction_sessions IS
'Shows active prediction sessions with job statistics and progress';

COMMENT ON VIEW public.prediction_model_results_detail IS
'Detailed view of model results joined with job and session context';

COMMENT ON VIEW public.prediction_job_summary IS
'Summary statistics for prediction jobs including model performance';

COMMENT ON VIEW public.model_performance_stats IS
'Aggregated performance statistics for each model type';

COMMENT ON VIEW public.recent_predictions IS
'Recent prediction activity for monitoring and debugging';

-- Record this migration
INSERT INTO public.migration_history (migration_name, notes)
VALUES ('007_views', 'Created helper views for querying and reporting')
ON CONFLICT (migration_name) DO NOTHING;