-- KDAPT Prediction Service Database Schema
-- Database: kdapt_predictions
-- Purpose: Store prediction sessions, question analysis, and internal data processing

-- Create dedicated database for prediction service
CREATE DATABASE kdapt_predictions;

-- Connect to the new database
\c kdapt_predictions;

-- ========================================
-- SESSION MANAGEMENT TABLES
-- ========================================

-- Core prediction sessions (file uploads + question-derived)
CREATE TABLE prediction_sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_name VARCHAR(255) NOT NULL,
    session_type VARCHAR(20) CHECK (session_type IN ('file_upload', 'question_derived', 'manual')) NOT NULL,
    source_type VARCHAR(50), -- 'csv', 'excel', 'wren_question', 'api', etc.

    -- File upload metadata
    original_filename VARCHAR(255),
    file_size_bytes BIGINT,
    file_mime_type VARCHAR(100),

    -- Question source metadata
    source_question_id UUID, -- Links to WrenAI asking_task.query_id
    source_database VARCHAR(100), -- Which client database (e.g., 'grand_harbor_hotel')

    -- Session status
    status VARCHAR(20) CHECK (status IN ('uploading', 'processing', 'ready', 'analyzing', 'completed', 'error')) DEFAULT 'processing',
    error_message TEXT,

    -- Data characteristics
    data_summary JSONB, -- Statistical summary, column info, etc.
    row_count INTEGER,
    column_count INTEGER,
    date_range JSONB, -- {start_date, end_date, frequency}

    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE, -- For cleanup

    -- Tags and categorization
    tags TEXT[],
    description TEXT,
    created_by VARCHAR(100) DEFAULT 'system'
);

-- Session data storage (actual dataset)
CREATE TABLE session_data (
    data_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES prediction_sessions(session_id) ON DELETE CASCADE,

    -- Data storage
    data_json JSONB NOT NULL, -- The actual dataset in JSON format
    data_hash VARCHAR(64), -- MD5 hash for deduplication

    -- Data preprocessing info
    original_columns TEXT[],
    processed_columns TEXT[],
    data_transformations JSONB, -- Log of transformations applied

    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- QUESTION ANALYSIS TABLES
-- ========================================

-- Track WrenAI questions and their analysis potential
CREATE TABLE wren_question_analysis (
    analysis_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Link to WrenAI
    wren_query_id UUID NOT NULL, -- asking_task.query_id from karya-internal
    wren_thread_id INTEGER, -- asking_task.thread_id
    original_question TEXT NOT NULL,

    -- Question metadata from WrenAI
    question_status VARCHAR(50), -- asking_task.status
    sql_query TEXT, -- extracted from detail JSON
    database_tables TEXT[], -- Tables referenced in query

    -- Prediction analysis
    prediction_potential VARCHAR(20) CHECK (prediction_potential IN ('high', 'medium', 'low', 'none')),
    prediction_reasoning TEXT,
    suggested_prediction_type VARCHAR(50), -- 'time_series', 'trend_analysis', 'forecasting', etc.

    -- Data characteristics inferred from query
    estimated_row_count INTEGER,
    time_columns TEXT[], -- Date/time columns identified
    numeric_columns TEXT[], -- Numeric columns that could be forecasted
    grouping_columns TEXT[], -- Categorical columns for grouping

    -- Session linkage
    associated_session_id UUID REFERENCES prediction_sessions(session_id),

    -- Analysis status
    analysis_status VARCHAR(20) CHECK (analysis_status IN ('pending', 'analyzed', 'session_created', 'skipped')) DEFAULT 'pending',
    analysis_error TEXT,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(wren_query_id) -- Prevent duplicate analysis
);

-- Cache for WrenAI question results
CREATE TABLE wren_question_results (
    result_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID REFERENCES wren_question_analysis(analysis_id) ON DELETE CASCADE,

    -- Cached SQL result
    result_data JSONB, -- The actual data returned by the SQL query
    result_hash VARCHAR(64), -- Hash for caching

    -- Result metadata
    execution_time_ms INTEGER,
    row_count INTEGER,
    column_count INTEGER,
    execution_timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Query execution info
    executed_sql TEXT,
    execution_engine VARCHAR(50), -- 'wren_engine', 'direct_db', etc.
    execution_status VARCHAR(20) CHECK (execution_status IN ('success', 'error', 'timeout')),
    execution_error TEXT,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(analysis_id) -- One result cache per analysis
);

-- ========================================
-- PREDICTION ANALYSIS TABLES
-- ========================================

-- Prediction jobs and their configurations
CREATE TABLE prediction_jobs (
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES prediction_sessions(session_id) ON DELETE CASCADE,

    -- Job configuration
    model_type VARCHAR(50) NOT NULL, -- 'SARIMA', 'LSTM', 'Prophet', 'XGBoost', 'MovingAverage'
    model_parameters JSONB, -- Model-specific parameters

    -- Target configuration
    target_column VARCHAR(255) NOT NULL,
    date_column VARCHAR(255),
    grouping_columns TEXT[],

    -- Forecasting parameters
    forecast_periods INTEGER, -- Number of periods to predict
    forecast_frequency VARCHAR(10), -- 'D', 'W', 'M', 'Q', 'Y'

    -- Job status
    status VARCHAR(20) CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')) DEFAULT 'queued',
    progress_percentage INTEGER DEFAULT 0,

    -- Results
    model_metrics JSONB, -- Accuracy metrics, validation scores
    prediction_results JSONB, -- The actual predictions
    model_artifacts BYTEA, -- Serialized model for reuse

    -- Execution info
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    execution_time_ms INTEGER,
    error_message TEXT,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100) DEFAULT 'system'
);

-- ========================================
-- INTEGRATION TABLES
-- ========================================

-- Track integration with WrenAI services
CREATE TABLE wren_integration_log (
    log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Integration activity
    activity_type VARCHAR(50), -- 'question_sync', 'result_fetch', 'prediction_create'
    source_service VARCHAR(50), -- 'wren-ui-latest', 'wren-ai-service', 'wren-engine'

    -- Request/response details
    request_payload JSONB,
    response_payload JSONB,
    status_code INTEGER,

    -- Timing
    execution_time_ms INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Associated records
    session_id UUID REFERENCES prediction_sessions(session_id),
    analysis_id UUID REFERENCES wren_question_analysis(analysis_id)
);

-- ========================================
-- CONFIGURATION TABLES
-- ========================================

-- Service configuration and preferences
CREATE TABLE service_config (
    config_key VARCHAR(100) PRIMARY KEY,
    config_value JSONB NOT NULL,
    config_description TEXT,
    is_system_config BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Insert default configurations
INSERT INTO service_config (config_key, config_value, config_description, is_system_config) VALUES
('wren_sync_enabled', 'true', 'Enable automatic syncing with WrenAI questions', true),
('wren_sync_interval_minutes', '5', 'Minutes between WrenAI question sync checks', true),
('session_retention_days', '30', 'Days to keep prediction sessions before cleanup', true),
('max_file_size_mb', '100', 'Maximum file upload size in MB', true),
('supported_file_types', '["csv", "xlsx", "xls", "json", "tsv"]', 'Supported file formats for upload', true),
('prediction_models', '["SARIMA", "LSTM", "Prophet", "XGBoost", "MovingAverage"]', 'Available prediction models', true),
('wren_database_url', '"postgres://wrenai:CHANGE_ME@postgres-kdapt:5432/karya-internal"', 'WrenAI database connection for question sync', true);

-- ========================================
-- INDEXES FOR PERFORMANCE
-- ========================================

-- Session management indexes
CREATE INDEX idx_sessions_type_status ON prediction_sessions(session_type, status);
CREATE INDEX idx_sessions_created ON prediction_sessions(created_at);
CREATE INDEX idx_sessions_source_question ON prediction_sessions(source_question_id) WHERE source_question_id IS NOT NULL;

-- Question analysis indexes
CREATE INDEX idx_wren_analysis_query_id ON wren_question_analysis(wren_query_id);
CREATE INDEX idx_wren_analysis_status ON wren_question_analysis(analysis_status);
CREATE INDEX idx_wren_analysis_potential ON wren_question_analysis(prediction_potential);
CREATE INDEX idx_wren_analysis_created ON wren_question_analysis(created_at);

-- Prediction job indexes
CREATE INDEX idx_prediction_jobs_session ON prediction_jobs(session_id);
CREATE INDEX idx_prediction_jobs_status ON prediction_jobs(status);
CREATE INDEX idx_prediction_jobs_model ON prediction_jobs(model_type);

-- Integration log indexes
CREATE INDEX idx_integration_log_activity ON wren_integration_log(activity_type, created_at);
CREATE INDEX idx_integration_log_session ON wren_integration_log(session_id) WHERE session_id IS NOT NULL;

-- ========================================
-- VIEWS FOR COMMON QUERIES
-- ========================================

-- Active sessions summary
CREATE VIEW active_sessions_summary AS
SELECT
    ps.session_id,
    ps.session_name,
    ps.session_type,
    ps.status,
    ps.row_count,
    ps.column_count,
    ps.original_filename,
    ps.source_question_id,
    ps.created_at,
    ps.updated_at,
    -- Count prediction jobs for this session
    (SELECT COUNT(*) FROM prediction_jobs pj WHERE pj.session_id = ps.session_id) as prediction_job_count,
    -- Latest prediction job status
    (SELECT status FROM prediction_jobs pj WHERE pj.session_id = ps.session_id ORDER BY created_at DESC LIMIT 1) as latest_prediction_status
FROM prediction_sessions ps
WHERE ps.status IN ('ready', 'analyzing', 'completed')
ORDER BY ps.created_at DESC;

-- Question analysis opportunities
CREATE VIEW question_analysis_opportunities AS
SELECT
    wqa.analysis_id,
    wqa.wren_query_id,
    wqa.original_question,
    wqa.prediction_potential,
    wqa.suggested_prediction_type,
    wqa.analysis_status,
    wqa.associated_session_id,
    -- Check if we have cached results
    CASE WHEN wqr.result_id IS NOT NULL THEN true ELSE false END as has_cached_results,
    wqr.row_count as result_row_count,
    wqa.created_at
FROM wren_question_analysis wqa
LEFT JOIN wren_question_results wqr ON wqa.analysis_id = wqr.analysis_id
WHERE wqa.prediction_potential IN ('high', 'medium')
ORDER BY
    CASE wqa.prediction_potential
        WHEN 'high' THEN 1
        WHEN 'medium' THEN 2
        ELSE 3
    END,
    wqa.created_at DESC;

-- Session performance metrics
CREATE VIEW session_performance_metrics AS
SELECT
    ps.session_id,
    ps.session_name,
    ps.session_type,
    -- Prediction job statistics
    COUNT(pj.job_id) as total_prediction_jobs,
    COUNT(CASE WHEN pj.status = 'completed' THEN 1 END) as completed_jobs,
    COUNT(CASE WHEN pj.status = 'failed' THEN 1 END) as failed_jobs,
    -- Performance metrics
    AVG(pj.execution_time_ms) as avg_execution_time_ms,
    MAX(pj.execution_time_ms) as max_execution_time_ms,
    -- Latest activity
    MAX(pj.completed_at) as last_prediction_completed
FROM prediction_sessions ps
LEFT JOIN prediction_jobs pj ON ps.session_id = pj.session_id
GROUP BY ps.session_id, ps.session_name, ps.session_type;

-- ========================================
-- FUNCTIONS AND TRIGGERS
-- ========================================

-- Update timestamp trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply updated_at triggers
CREATE TRIGGER update_prediction_sessions_updated_at BEFORE UPDATE ON prediction_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_wren_question_analysis_updated_at BEFORE UPDATE ON wren_question_analysis
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_service_config_updated_at BEFORE UPDATE ON service_config
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ========================================
-- USER AND PERMISSIONS
-- ========================================

-- Create dedicated prediction service user
CREATE USER prediction_service WITH PASSWORD 'CHANGE_ME';

-- Grant necessary permissions
GRANT CONNECT ON DATABASE kdapt_predictions TO prediction_service;
GRANT USAGE ON SCHEMA public TO prediction_service;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO prediction_service;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO prediction_service;

-- Grant permissions for future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO prediction_service;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO prediction_service;

-- ========================================
-- SUMMARY OUTPUT
-- ========================================

SELECT 'Prediction Service database schema created successfully!' as status;
SELECT 'Database: kdapt_predictions' as database_name;
SELECT 'Username: prediction_service' as username;
SELECT 'Password: CHANGE_ME' as password;

-- Table summary
SELECT
    schemaname,
    tablename,
    tableowner
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;