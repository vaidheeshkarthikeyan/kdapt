-- =====================================================
-- KDAPT Prediction Service Migration 001
-- Database Setup and Foundation
-- =====================================================
--
-- Purpose: Create database and basic infrastructure
-- Dependencies: PostgreSQL 15+
-- Extensions: None (uses built-in plpgsql)
--

-- Create database if it doesn't exist (must be run with superuser or database owner)
-- Note: This command typically needs to be run outside a transaction
-- For automated deployment, this should be handled by the runner script

-- Ensure we're using the correct database
-- This migration assumes we're already connected to 'kdapt' database

-- Create schema if needed (using public schema)
-- CREATE SCHEMA IF NOT EXISTS public;

-- Use existing migration_history table from Docker system
-- The table is managed by the unified Docker migration runner
-- Structure: id, service_name, schema_name, migration_name, applied_at, checksum, status

-- Ensure the migration_history table exists with expected structure
CREATE TABLE IF NOT EXISTS public.migration_history (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(50) NOT NULL,
    schema_name VARCHAR(50) NOT NULL,
    migration_name VARCHAR(100) NOT NULL,
    applied_at TIMESTAMP DEFAULT NOW(),
    checksum VARCHAR(64),
    status VARCHAR(20) DEFAULT 'success',
    UNIQUE(service_name, migration_name)
);

-- Add indexes if they don't exist
CREATE INDEX IF NOT EXISTS idx_migration_history_service
    ON public.migration_history(service_name);
CREATE INDEX IF NOT EXISTS idx_migration_history_schema
    ON public.migration_history(schema_name);

-- Note: This migration will be automatically recorded by the Docker migration runner
-- No manual INSERT needed here

-- Add comment
COMMENT ON TABLE public.migration_history IS
'Tracks all applied database migrations for KDAPT prediction service';