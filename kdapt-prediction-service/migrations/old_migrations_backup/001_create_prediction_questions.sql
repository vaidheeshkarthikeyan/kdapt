-- KDAPT Prediction Service - Question Preprocessing Schema Rollback
-- Drops all prediction-related tables and schema

-- Drop views
DROP VIEW IF EXISTS prediction.active_sessions;
DROP VIEW IF EXISTS prediction.recent_predictions;
DROP VIEW IF EXISTS prediction.ready_questions;

-- Drop tables (order matters due to foreign key constraints)
DROP TABLE IF EXISTS prediction.session_data;
DROP TABLE IF EXISTS prediction.upload_sessions;
DROP TABLE IF EXISTS prediction.processing_status;
DROP TABLE IF EXISTS prediction.prediction_insights;
DROP TABLE IF EXISTS prediction.prediction_requests;
DROP TABLE IF EXISTS prediction.preprocessed_questions;

-- Drop types
DROP TYPE IF EXISTS prediction.process_type;
DROP TYPE IF EXISTS prediction.insight_type;
DROP TYPE IF EXISTS prediction.source_type;
DROP TYPE IF EXISTS prediction.job_status;
DROP TYPE IF EXISTS prediction.prediction_status;
DROP TYPE IF EXISTS prediction.question_status;

-- Drop schema
DROP SCHEMA IF EXISTS prediction;