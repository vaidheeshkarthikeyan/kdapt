# KDAPT Prediction Service Database Migrations

This directory contains simplified, clean database migration scripts for the KDAPT Prediction Service. These migrations are designed to be easily deployable on fresh VMs without complex dependencies.

## ✨ Features

- **Pure SQL Files**: All database schemas are defined in plain SQL for transparency
- **Idempotent**: Migrations can be run multiple times safely
- **Portable**: Works on any PostgreSQL 15+ instance
- **Two Runners**: Choose between Python or Shell script runners
- **Checksums**: Track migration changes with MD5 checksums
- **No Dependencies**: No ORM or migration framework required

## 📁 Structure

```
migrations/
├── sql/                           # SQL migration files
│   ├── 001_database_setup.sql    # Database foundation & migration tracking
│   ├── 002_functions_triggers.sql # Reusable functions and triggers
│   ├── 003_prediction_sessions.sql # Main sessions table
│   ├── 004_prediction_jobs.sql   # Jobs table with foreign keys
│   ├── 005_prediction_model_results.sql # Model results table
│   ├── 006_indexes.sql           # Performance indexes
│   └── 007_views.sql              # Helper views for querying
├── run_migrations.py              # Python migration runner
├── run_migrations.sh              # Shell script runner
└── README.md                      # This file
```

## 🚀 Quick Start

### Option 1: Using Docker Migration System (Recommended)

The KDAPT project uses a unified Docker migration system that handles all services:

```bash
# Run kdapt-prediction-service migrations specifically
cd docker
docker-compose -f docker-compose.dev.yaml run --rm kdapt-migrations node migrate.js --service kdapt-prediction-service

# Run migrations for all services
docker-compose -f docker-compose.dev.yaml run --rm kdapt-migrations node migrate.js --all

# Check migration status
docker-compose -f docker-compose.dev.yaml run --rm kdapt-migrations node migrate.js --status

# The kdapt-migrations service automatically runs during docker-compose up
docker-compose -f docker-compose.dev.yaml up -d
```

### Option 2: Using Standalone Python Runner

```bash
# With default settings (localhost:7432)
python3 run_migrations.py

# With custom database connection
python3 run_migrations.py --host db.example.com --port 5432 --user myuser --password mypass --database mydb

# Using environment variables
export POSTGRES_HOST=db.example.com
export POSTGRES_PORT=5432
export POSTGRES_USER=myuser
export POSTGRES_PASSWORD=mypassword
export POSTGRES_DB=kdapt

python3 run_migrations.py --verbose
```

### Option 3: Using Standalone Shell Runner

```bash
# With default settings
./run_migrations.sh

# Using environment variables
export POSTGRES_HOST=db.example.com
export POSTGRES_PORT=5432
export POSTGRES_USER=myuser
export POSTGRES_PASSWORD=mypassword
export POSTGRES_DB=kdapt

./run_migrations.sh
```

## 🗄️ Database Schema

### Tables Created

1. **migration_history** - Tracks applied migrations
2. **prediction_sessions** - Main data sessions table
3. **prediction_jobs** - ML prediction jobs
4. **prediction_model_results** - Individual model results

### Key Relationships

```
prediction_sessions (1) → (many) prediction_jobs
prediction_jobs (1) → (many) prediction_model_results (CASCADE DELETE)
```

### Data Types

- **UUIDs**: Used for all primary keys (session_id, job_id, result_id)
- **JSONB**: Used for flexible data storage (metrics, parameters, results)
- **Check Constraints**: Used instead of ENUMs for portability
- **Timestamps**: All tables have created_at and updated_at

## 🔧 Environment Variables

| Variable          | Default    | Description            |
| ----------------- | ---------- | ---------------------- |
| POSTGRES_HOST     | localhost  | PostgreSQL server host |
| POSTGRES_PORT     | 7432       | PostgreSQL server port |
| POSTGRES_USER     | wrenai     | Database user          |
| POSTGRES_PASSWORD | <your-password> | Database password      |
| POSTGRES_DB       | kdapt      | Database name          |

## 📊 Migration Features

### Each SQL File Includes:

- **Header Comments**: Purpose and dependencies
- **CREATE IF NOT EXISTS**: Safe for re-running
- **Constraints**: Foreign keys, checks, unique constraints
- **Indexes**: Performance optimization
- **Comments**: Table and column documentation
- **Migration Record**: Self-registers in migration_history

### Runner Features:

- **Auto Database Creation**: Creates database if it doesn't exist
- **Checksum Validation**: Detects if migration files changed
- **Order Execution**: Runs migrations in numerical order
- **Error Handling**: Stops on first failure
- **Progress Tracking**: Shows which migrations are applied
- **Idempotent**: Skips already applied migrations

## 🔍 Verifying Installation

After running migrations, verify the schema:

```bash
# List all tables
psql -h localhost -p 7432 -U wrenai -d kdapt -c "\dt public.*"

# Check a specific table structure
psql -h localhost -p 7432 -U wrenai -d kdapt -c "\d public.prediction_sessions"

# List all views
psql -h localhost -p 7432 -U wrenai -d kdapt -c "\dv public.*"

# Check migration history
psql -h localhost -p 7432 -U wrenai -d kdapt -c "SELECT * FROM public.migration_history ORDER BY applied_at"
```

## 🐳 Docker Integration

The KDAPT project includes a unified migration system that runs automatically:

### Automatic Migration Execution

When running the full KDAPT stack, migrations run automatically:

```bash
cd docker
docker-compose -f docker-compose.dev.yaml up -d
# kdapt-migrations service runs automatically during startup
```

### Migration Service Details

The `kdapt-migrations` service in docker-compose.dev.yaml:

```yaml
kdapt-migrations:
  build:
    context: ..
    dockerfile: docker/Dockerfile.migrate
  environment:
    POSTGRES_HOST: postgres-kdapt
    POSTGRES_PORT: 5432
    POSTGRES_USER: wrenai
    POSTGRES_PASSWORD: <your-password>
    POSTGRES_DB: kdapt
  command: ["node", "migrate.js", "--all"]
  restart: "no" # Run once only
  depends_on:
    - postgres-kdapt
```

### Docker Migration Files Structure

The Docker system expects migrations in the `/up/` directory:

```
migrations/
├── up/                    # ← Docker reads from here
│   ├── 001_database_setup.sql
│   ├── 002_functions_triggers.sql
│   └── ...
├── down/                  # ← For rollbacks (optional)
├── sql/                   # ← Standalone scripts (backup)
└── run_migrations.py      # ← Standalone runner
```

### Fresh VM Deployment with Docker

For deploying on a new VM:

```bash
# Clone repository
git clone <repository-url>
cd kdaptwwa19

# Start all services (migrations run automatically)
cd docker
docker-compose -f docker-compose.dev.yaml up -d

# Verify migration status
docker-compose -f docker-compose.dev.yaml run --rm kdapt-migrations node migrate.js --status
```

## 🆕 Adding New Migrations

To add a new migration:

1. Create a new SQL file with the next number in the `/up/` directory:

   ```bash
   touch up/008_your_migration_name.sql
   ```

2. Follow the template:

   ```sql
   -- =====================================================
   -- KDAPT Prediction Service Migration 008
   -- Your Migration Purpose
   -- =====================================================
   --
   -- Purpose: Describe what this migration does
   -- Dependencies: 007_views.sql
   --

   -- Your SQL here

   -- Note: This migration will be automatically recorded by the Docker migration runner
   ```

3. Run the migration using Docker:

   ```bash
   cd docker
   docker-compose -f docker-compose.dev.yaml build kdapt-migrations  # Rebuild to include new file
   docker-compose -f docker-compose.dev.yaml run --rm kdapt-migrations node migrate.js --service kdapt-prediction-service
   ```

4. Or run using standalone Python runner:
   ```bash
   # Copy to sql/ directory first
   cp up/008_your_migration_name.sql sql/
   python3 run_migrations.py
   ```

## 🔄 Rollback Strategy

Migrations are designed to be forward-only. For rollbacks:

1. Create a new migration that reverses the changes
2. Use database backups for major rollbacks
3. Test migrations in staging first

## 🐛 Troubleshooting

### Common Issues

**Permission Denied**

- Ensure PostgreSQL user has CREATE DATABASE privilege
- Check file permissions on migration scripts

**Connection Refused**

- Verify PostgreSQL is running
- Check host and port settings
- Ensure network connectivity

**Migration Already Applied**

- This is normal - migrations are idempotent
- Check migration_history table for details

**Checksum Mismatch**

- Migration file was modified after being applied
- Review changes and create a new migration if needed

### Debug Mode

Use verbose mode to see detailed execution:

```bash
python3 run_migrations.py --verbose
```

## 📝 Notes

- **PostgreSQL 15+**: Required for gen_random_uuid() function
- **Extensions**: Uses only built-in plpgsql (no additional extensions needed)
- **Encoding**: All files use UTF-8 encoding
- **Line Endings**: Use LF (Unix) line endings

## 🏗️ VM Deployment Checklist

For deploying on a fresh VM:

1. ✅ Install PostgreSQL 15+
2. ✅ Install Python 3.8+ with psycopg2 (for Python runner)
3. ✅ Clone the repository
4. ✅ Set environment variables
5. ✅ Run migrations: `python3 run_migrations.py`
6. ✅ Verify with psql commands above
7. ✅ Start application services

---

_Last Updated: December 2024_
_Migration Version: 1.0.0_
