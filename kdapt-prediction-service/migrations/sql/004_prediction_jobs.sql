-- =====================================================
-- KDAPT Prediction Service Migration 004
-- Prediction Jobs Table
-- =====================================================
--
-- Purpose: Create prediction_jobs table for tracking ML prediction jobs
-- Dependencies: 003_prediction_sessions.sql
--

-- Create prediction_jobs table
CREATE TABLE IF NOT EXISTS public.prediction_jobs (
    -- Primary key
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Foreign key to prediction_sessions
    session_id UUID NOT NULL,

    -- Job configuration
    model_type VARCHAR(50) NOT NULL,
    model_parameters JSONB DEFAULT '{}',

    -- Target configuration
    target_column VARCHAR(255) NOT NULL,
    date_column VARCHAR(255),

    -- Forecasting parameters
    forecast_periods INTEGER DEFAULT 5,
    forecast_frequency VARCHAR(10) DEFAULT 'daily',

    -- Job status and progress
    status VARCHAR(20) DEFAULT 'queued',
    progress_percentage INTEGER DEFAULT 0,

    -- Results storage
    model_metrics JSONB DEFAULT '{}',
    prediction_results JSONB DEFAULT '{}',

    -- Execution information
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    execution_time_ms INTEGER,
    error_message TEXT,

    -- Audit fields
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100) DEFAULT 'system',
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    failed_at TIMESTAMP WITH TIME ZONE,

    -- Constraints
    CONSTRAINT check_job_status CHECK (
        status IN ('queued', 'created', 'running', 'completed', 'failed', 'cancelled')
    ),
    CONSTRAINT check_progress CHECK (
        progress_percentage >= 0 AND progress_percentage <= 100
    )
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_prediction_jobs_session
    ON public.prediction_jobs(session_id);

CREATE INDEX IF NOT EXISTS idx_prediction_jobs_status
    ON public.prediction_jobs(status);

CREATE INDEX IF NOT EXISTS idx_prediction_jobs_model
    ON public.prediction_jobs(model_type);

CREATE INDEX IF NOT EXISTS idx_prediction_jobs_created
    ON public.prediction_jobs(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_prediction_jobs_session_id
    ON public.prediction_jobs(session_id);

-- Create trigger for updating updated_at timestamp
DROP TRIGGER IF EXISTS update_prediction_jobs_updated_at ON public.prediction_jobs;
CREATE TRIGGER update_prediction_jobs_updated_at
    BEFORE UPDATE ON public.prediction_jobs
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- Add comments for documentation
COMMENT ON TABLE public.prediction_jobs IS
'Tracks individual prediction jobs with their configuration, status, and results';

COMMENT ON COLUMN public.prediction_jobs.job_id IS
'Unique identifier for the prediction job (UUID)';

COMMENT ON COLUMN public.prediction_jobs.session_id IS
'Reference to the prediction_sessions table for data source';

COMMENT ON COLUMN public.prediction_jobs.model_type IS
'Type of prediction model or ensemble (e.g., sarima, prophet, lstm, xgboost, moving_average, ensemble)';

COMMENT ON COLUMN public.prediction_jobs.model_parameters IS
'JSONB containing model-specific parameters and configuration';

COMMENT ON COLUMN public.prediction_jobs.target_column IS
'Name of the column being predicted';

COMMENT ON COLUMN public.prediction_jobs.date_column IS
'Name of the date/time column for time series predictions';

COMMENT ON COLUMN public.prediction_jobs.forecast_periods IS
'Number of future periods to predict';

COMMENT ON COLUMN public.prediction_jobs.forecast_frequency IS
'Frequency of predictions (daily, weekly, monthly)';

COMMENT ON COLUMN public.prediction_jobs.status IS
'Current status of the job: queued, created, running, completed, failed, cancelled';

COMMENT ON COLUMN public.prediction_jobs.prediction_results IS
'JSONB containing aggregated prediction results from all models';

COMMENT ON COLUMN public.prediction_jobs.model_metrics IS
'JSONB containing performance metrics for the prediction models';

-- Record this migration
INSERT INTO public.migration_history (migration_name, notes)
VALUES ('004_prediction_jobs', 'Created prediction_jobs table with indexes and triggers')
ON CONFLICT (migration_name) DO NOTHING;