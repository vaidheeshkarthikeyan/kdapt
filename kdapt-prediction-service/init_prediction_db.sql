-- KDAPT Prediction Service Database Schema Initialization
-- This script sets up the database schema needed for the prediction service

-- Create the prediction schema if it doesn't exist
CREATE SCHEMA IF NOT EXISTS prediction;

-- Set the search path to include our new schema
SET search_path TO prediction, public;

-- ========================================
-- PREPROCESSED QUESTIONS TABLE
-- ========================================

-- Table to store analyzed questions ready for prediction
CREATE TABLE IF NOT EXISTS prediction.preprocessed_questions (
    id SERIAL PRIMARY KEY,
    source_question_id VARCHAR(255), -- Links to original question ID (from Wren-UI)
    source_type VARCHAR(50) DEFAULT 'wren_ui' CHECK (source_type IN ('wren_ui', 'manual', 'api')),
    project_id INTEGER,

    -- Question content
    original_question TEXT NOT NULL,
    original_sql TEXT,
    suggested_prediction_question TEXT NOT NULL,

    -- Analysis results
    data_analysis JSONB,
    prediction_config JSONB,
    confidence_score NUMERIC(3,2) CHECK (confidence_score >= 0 AND confidence_score <= 1),

    -- Status tracking
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'analyzed', 'ready', 'session_created', 'skipped')),
    error_details TEXT,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP WITH TIME ZONE
);

-- ========================================
-- PREDICTION SESSIONS TABLE
-- ========================================

-- Table to track prediction execution sessions
CREATE TABLE IF NOT EXISTS prediction.prediction_sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id INTEGER REFERENCES prediction.preprocessed_questions(id),

    -- Session configuration
    models TEXT[] DEFAULT '{"sarima", "prophet"}',
    periods INTEGER DEFAULT 30,
    frequency VARCHAR(20) DEFAULT 'daily',

    -- Execution status
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    progress_percentage INTEGER DEFAULT 0 CHECK (progress_percentage >= 0 AND progress_percentage <= 100),

    -- Results
    prediction_results JSONB,
    model_metrics JSONB,
    error_message TEXT,

    -- Timing
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    execution_time_ms INTEGER,

    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100) DEFAULT 'system'
);

-- ========================================
-- INDEXES FOR PERFORMANCE
-- ========================================

-- Indexes for preprocessed_questions
CREATE INDEX IF NOT EXISTS idx_preprocessed_questions_source ON prediction.preprocessed_questions(source_question_id, source_type);
CREATE INDEX IF NOT EXISTS idx_preprocessed_questions_status ON prediction.preprocessed_questions(status);
CREATE INDEX IF NOT EXISTS idx_preprocessed_questions_confidence ON prediction.preprocessed_questions(confidence_score DESC);
CREATE INDEX IF NOT EXISTS idx_preprocessed_questions_created ON prediction.preprocessed_questions(created_at DESC);

-- Indexes for prediction_sessions
CREATE INDEX IF NOT EXISTS idx_prediction_sessions_question ON prediction.prediction_sessions(question_id);
CREATE INDEX IF NOT EXISTS idx_prediction_sessions_status ON prediction.prediction_sessions(status);
CREATE INDEX IF NOT EXISTS idx_prediction_sessions_created ON prediction.prediction_sessions(created_at DESC);

-- ========================================
-- UPDATE TRIGGERS
-- ========================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION prediction.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Trigger for preprocessed_questions
DROP TRIGGER IF EXISTS update_preprocessed_questions_updated_at ON prediction.preprocessed_questions;
CREATE TRIGGER update_preprocessed_questions_updated_at
    BEFORE UPDATE ON prediction.preprocessed_questions
    FOR EACH ROW
    EXECUTE FUNCTION prediction.update_updated_at_column();

-- ========================================
-- VIEWS FOR COMMON QUERIES
-- ========================================

-- View for ready questions with session count
CREATE OR REPLACE VIEW prediction.ready_questions_summary AS
SELECT
    pq.*,
    COUNT(ps.session_id) as prediction_count,
    MAX(ps.completed_at) as last_prediction_at,
    MAX(ps.status) as last_prediction_status
FROM prediction.preprocessed_questions pq
LEFT JOIN prediction.prediction_sessions ps ON pq.id = ps.question_id
WHERE pq.status IN ('ready', 'analyzed')
GROUP BY pq.id
ORDER BY pq.confidence_score DESC, pq.created_at DESC;

-- View for active prediction sessions
CREATE OR REPLACE VIEW prediction.active_sessions AS
SELECT
    ps.*,
    pq.original_question,
    pq.suggested_prediction_question,
    pq.confidence_score
FROM prediction.prediction_sessions ps
JOIN prediction.preprocessed_questions pq ON ps.question_id = pq.id
WHERE ps.status IN ('pending', 'running')
ORDER BY ps.created_at DESC;

-- ========================================
-- SAMPLE DATA (for testing)
-- ========================================

-- Insert a sample preprocessed question (only if table is empty)
INSERT INTO prediction.preprocessed_questions (
    source_question_id,
    source_type,
    project_id,
    original_question,
    original_sql,
    suggested_prediction_question,
    data_analysis,
    prediction_config,
    confidence_score,
    status
)
SELECT
    'sample_1',
    'manual',
    1,
    'What were the sales trends for the last 6 months?',
    'SELECT DATE_TRUNC(''month'', order_date) as month, SUM(total_amount) as sales FROM orders WHERE order_date >= CURRENT_DATE - INTERVAL ''6 months'' GROUP BY 1 ORDER BY 1',
    'Predict future sales trends based on historical patterns',
    '{"temporal_patterns": ["Monthly seasonality detected", "Growth trend identified"], "data_quality": "High"}',
    '{"suggested_models": ["sarima", "prophet"], "default_periods": 30, "frequency": "daily"}',
    0.95,
    'ready'
WHERE NOT EXISTS (SELECT 1 FROM prediction.preprocessed_questions LIMIT 1);

-- ========================================
-- PERMISSIONS
-- ========================================

-- Grant usage on schema
GRANT USAGE ON SCHEMA prediction TO PUBLIC;

-- Grant permissions on tables
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA prediction TO PUBLIC;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA prediction TO PUBLIC;

-- Grant permissions on future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA prediction GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA prediction GRANT USAGE, SELECT ON SEQUENCES TO PUBLIC;

-- ========================================
-- VERIFICATION
-- ========================================

-- Display table information
\echo 'Prediction service database schema initialized successfully!'
\echo ''
\echo 'Tables created:'
\dt prediction.*

\echo ''
\echo 'Views created:'
\dv prediction.*

\echo ''
\echo 'Sample data count:'
SELECT 'preprocessed_questions' as table_name, COUNT(*) as row_count FROM prediction.preprocessed_questions
UNION ALL
SELECT 'prediction_sessions' as table_name, COUNT(*) as row_count FROM prediction.prediction_sessions;