-- Down Migration: Remove prediction_jobs and prediction_sessions tables from public schema

-- Drop the view
DROP VIEW IF EXISTS public.active_prediction_sessions;

-- Drop triggers
DROP TRIGGER IF EXISTS update_prediction_sessions_updated_at ON public.prediction_sessions;

-- Drop function (if not used elsewhere)
-- DROP FUNCTION IF EXISTS update_updated_at_column();

-- Drop tables (this will also drop indexes and constraints)
DROP TABLE IF EXISTS public.prediction_jobs;
DROP TABLE IF EXISTS public.prediction_sessions;