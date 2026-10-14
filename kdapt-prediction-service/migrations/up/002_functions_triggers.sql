-- =====================================================
-- KDAPT Prediction Service Migration 002
-- Reusable Functions and Triggers
-- =====================================================
--
-- Purpose: Create common functions and triggers used across tables
-- Dependencies: 001_database_setup.sql
--

-- Function to automatically update updated_at timestamp
CREATE OR REPLACE FUNCTION public.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Function for model results updated_at trigger (specific naming for compatibility)
CREATE OR REPLACE FUNCTION public.update_model_results_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Add comments for documentation
COMMENT ON FUNCTION public.update_updated_at_column() IS
'Generic trigger function to update updated_at timestamp on row modification';

COMMENT ON FUNCTION public.update_model_results_updated_at() IS
'Trigger function specifically for prediction_model_results table';

-- Note: This migration will be automatically recorded by the Docker migration runner
