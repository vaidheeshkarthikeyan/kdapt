-- Migration: Add model_results table for individual model tracking
-- This allows storing each model's results separately with rich metadata

-- Create prediction_model_results table
CREATE TABLE IF NOT EXISTS public.prediction_model_results (
    result_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID NOT NULL REFERENCES public.prediction_jobs(job_id) ON DELETE CASCADE,
    session_id UUID NOT NULL,

    -- Model identification
    model_name VARCHAR(50) NOT NULL,
    model_version VARCHAR(20) DEFAULT '1.0.0',

    -- Model configuration used
    model_parameters JSONB DEFAULT '{}',

    -- Execution details
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    execution_time_ms INTEGER,
    status VARCHAR(20) CHECK (status IN ('pending', 'running', 'completed', 'failed')) DEFAULT 'pending',

    -- Prediction results
    prediction_values JSONB NOT NULL DEFAULT '[]', -- Array of predicted values
    prediction_dates JSONB NOT NULL DEFAULT '[]',  -- Array of prediction dates
    confidence_intervals JSONB DEFAULT '{}',       -- {"upper": [...], "lower": [...]}

    -- Model performance metrics
    metrics JSONB DEFAULT '{}', -- {"mae": 1.2, "rmse": 1.5, "mape": 8.3}
    confidence_score FLOAT DEFAULT 0.0,

    -- Data characteristics analyzed
    training_data_points INTEGER,
    data_frequency VARCHAR(20),
    seasonality_detected BOOLEAN DEFAULT FALSE,
    trend_detected VARCHAR(50) DEFAULT 'none', -- 'increasing', 'decreasing', 'none', 'variable'

    -- Error handling
    error_message TEXT,
    fallback_used BOOLEAN DEFAULT FALSE,
    fallback_reason VARCHAR(255),

    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(job_id, model_name)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_model_results_job ON public.prediction_model_results(job_id);
CREATE INDEX IF NOT EXISTS idx_model_results_session ON public.prediction_model_results(session_id);
CREATE INDEX IF NOT EXISTS idx_model_results_model ON public.prediction_model_results(model_name);
CREATE INDEX IF NOT EXISTS idx_model_results_status ON public.prediction_model_results(status);
CREATE INDEX IF NOT EXISTS idx_model_results_created ON public.prediction_model_results(created_at DESC);

-- Create trigger function for updating updated_at timestamp
CREATE OR REPLACE FUNCTION update_model_results_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply updated_at trigger to prediction_model_results
DROP TRIGGER IF EXISTS update_model_results_updated_at ON public.prediction_model_results;
CREATE TRIGGER update_model_results_updated_at
    BEFORE UPDATE ON public.prediction_model_results
    FOR EACH ROW EXECUTE FUNCTION update_model_results_updated_at();

-- Create a view for easy querying of model results with job details
CREATE OR REPLACE VIEW public.prediction_model_results_detail AS
SELECT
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
    mr.started_at,
    mr.completed_at,
    mr.created_at,
    -- Join job details
    pj.target_column,
    pj.date_column,
    pj.forecast_periods,
    pj.forecast_frequency,
    pj.status as job_status,
    pj.created_at as job_created_at
FROM public.prediction_model_results mr
JOIN public.prediction_jobs pj ON mr.job_id = pj.job_id;

-- Add comments for documentation
COMMENT ON TABLE public.prediction_model_results IS 'Store individual model prediction results with detailed metadata';
COMMENT ON COLUMN public.prediction_model_results.model_parameters IS 'JSONB storing model-specific configuration used for this prediction';
COMMENT ON COLUMN public.prediction_model_results.prediction_values IS 'JSONB array of predicted values';
COMMENT ON COLUMN public.prediction_model_results.prediction_dates IS 'JSONB array of prediction dates corresponding to values';
COMMENT ON COLUMN public.prediction_model_results.confidence_intervals IS 'JSONB object with upper and lower confidence bounds';
COMMENT ON COLUMN public.prediction_model_results.metrics IS 'JSONB object with model performance metrics (MAE, RMSE, MAPE, etc.)';
COMMENT ON COLUMN public.prediction_model_results.confidence_score IS 'Overall confidence score (0.0 to 1.0) for this model prediction';

-- Sample data insertion example (commented out)
/*
INSERT INTO public.prediction_model_results (
    job_id, session_id, model_name, status, prediction_values, prediction_dates,
    metrics, confidence_score, execution_time_ms
) VALUES (
    'sample-job-uuid'::uuid,
    'sample-session-uuid'::uuid,
    'sarima',
    'completed',
    '[75.2, 76.1, 77.3, 78.0, 76.8]'::jsonb,
    '["2024-12-11", "2024-12-12", "2024-12-13", "2024-12-14", "2024-12-15"]'::jsonb,
    '{"mae": 1.24, "rmse": 1.67, "mape": 2.8}'::jsonb,
    0.85,
    1250
);
*/