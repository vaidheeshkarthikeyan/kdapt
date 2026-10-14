-- Rollback: Remove added columns from prediction_jobs table

-- Remove trigger
DROP TRIGGER IF EXISTS update_prediction_jobs_updated_at ON public.prediction_jobs;

-- Remove added columns
ALTER TABLE public.prediction_jobs
DROP COLUMN IF EXISTS updated_at,
DROP COLUMN IF EXISTS failed_at;