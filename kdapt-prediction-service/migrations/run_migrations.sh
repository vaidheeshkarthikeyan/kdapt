#!/bin/bash

# =====================================================
# KDAPT Prediction Service Migration Runner (Shell)
# =====================================================
#
# Simple shell script to run PostgreSQL migrations
# Alternative to Python runner for environments without Python
#

set -e  # Exit on error

# Configuration from environment or defaults
POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-7432}"
POSTGRES_USER="${POSTGRES_USER:-wrenai}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}"
POSTGRES_DB="${POSTGRES_DB:-kdapt}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
SQL_DIR="${SCRIPT_DIR}/sql"

# Export password for psql
export PGPASSWORD="${POSTGRES_PASSWORD}"

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Function to check if database exists
database_exists() {
    psql -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" \
        -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${POSTGRES_DB}'" 2>/dev/null | grep -q 1
}

# Function to create database if it doesn't exist
create_database() {
    if database_exists; then
        print_status "Database '${POSTGRES_DB}' already exists"
    else
        print_status "Creating database '${POSTGRES_DB}'..."
        psql -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" \
            -d postgres -c "CREATE DATABASE ${POSTGRES_DB}" 2>/dev/null
        print_success "Database created successfully"
    fi
}

# Function to check if migration is already applied
is_migration_applied() {
    local migration_name="$1"
    local result=$(psql -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" \
        -d "${POSTGRES_DB}" -tAc \
        "SELECT 1 FROM public.migration_history WHERE migration_name='${migration_name}'" 2>/dev/null || echo "")

    if [ "$result" = "1" ]; then
        return 0  # Migration already applied
    else
        return 1  # Migration not applied
    fi
}

# Function to apply a single migration
apply_migration() {
    local file_path="$1"
    local migration_name=$(basename "$file_path" .sql)

    # Check if migration_history table exists (001 creates it)
    if [[ "$migration_name" != "001_database_setup" ]]; then
        if is_migration_applied "$migration_name"; then
            print_warning "Skipping ${migration_name} (already applied)"
            return 0
        fi
    fi

    print_status "Applying migration: ${migration_name}"

    if psql -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" \
        -d "${POSTGRES_DB}" -f "$file_path" > /dev/null 2>&1; then
        print_success "Successfully applied: ${migration_name}"
        return 0
    else
        print_error "Failed to apply: ${migration_name}"
        return 1
    fi
}

# Main execution
main() {
    print_status "=========================================="
    print_status "KDAPT Prediction Service Migration Runner"
    print_status "=========================================="
    print_status "Host: ${POSTGRES_HOST}:${POSTGRES_PORT}"
    print_status "Database: ${POSTGRES_DB}"
    print_status "User: ${POSTGRES_USER}"
    echo ""

    # Check if psql is available
    if ! command -v psql &> /dev/null; then
        print_error "psql command not found. Please install PostgreSQL client."
        exit 1
    fi

    # Check if SQL directory exists
    if [ ! -d "$SQL_DIR" ]; then
        print_error "SQL directory not found: $SQL_DIR"
        exit 1
    fi

    # Create database if needed
    create_database

    # Get list of migration files
    migration_files=($(ls -1 "$SQL_DIR"/*.sql 2>/dev/null | sort))

    if [ ${#migration_files[@]} -eq 0 ]; then
        print_warning "No migration files found in $SQL_DIR"
        exit 0
    fi

    print_status "Found ${#migration_files[@]} migration files"
    echo ""

    # Apply each migration
    success_count=0
    failed_count=0

    for file in "${migration_files[@]}"; do
        if apply_migration "$file"; then
            ((success_count++))
        else
            ((failed_count++))
            print_error "Migration failed, stopping execution"
            break
        fi
    done

    # Print summary
    echo ""
    print_status "=========================================="
    print_status "Migration Summary:"
    print_success "  Successful: $success_count"
    if [ $failed_count -gt 0 ]; then
        print_error "  Failed: $failed_count"
    else
        print_status "  Failed: 0"
    fi
    print_status "  Total: ${#migration_files[@]}"
    print_status "=========================================="

    # Exit with appropriate code
    if [ $failed_count -gt 0 ]; then
        exit 1
    else
        exit 0
    fi
}

# Run main function
main "$@"