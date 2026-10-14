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

-- Check if old migration_history table exists and rename it
DO $$
BEGIN
    -- Check if migration_history table exists with old structure
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public'
        AND table_name = 'migration_history'
        AND column_name = 'service_name'
    ) THEN
        -- Rename old table to preserve history
        ALTER TABLE IF EXISTS public.migration_history
        RENAME TO migration_history_old;
    END IF;
END $$;

-- Create new migration history table to track applied migrations
CREATE TABLE IF NOT EXISTS public.migration_history (
    migration_id SERIAL PRIMARY KEY,
    migration_name VARCHAR(255) NOT NULL UNIQUE,
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    applied_by VARCHAR(100) DEFAULT CURRENT_USER,
    checksum VARCHAR(32), -- MD5 of migration content for verification
    notes TEXT
);

-- Create indexes for migration history
CREATE INDEX IF NOT EXISTS idx_migration_history_name
    ON public.migration_history(migration_name);
CREATE INDEX IF NOT EXISTS idx_migration_history_applied
    ON public.migration_history(applied_at DESC);

-- Record this migration
INSERT INTO public.migration_history (migration_name, notes)
VALUES ('001_database_setup', 'Initial database setup and migration tracking')
ON CONFLICT (migration_name) DO NOTHING;

-- Add comment
COMMENT ON TABLE public.migration_history IS
'Tracks all applied database migrations for KDAPT prediction service';