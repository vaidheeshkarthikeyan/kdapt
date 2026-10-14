#!/bin/bash
set -e

echo "🔄 Starting KDAPT Prediction Service..."
echo "📊 Prediction Database URL: $PREDICTION_DATABASE_URL"

# Extract database connection details from PREDICTION_DATABASE_URL
# Handle URL format: postgres://user:pass@host:port/db
if [ -n "$PREDICTION_DATABASE_URL" ]; then
    # Remove postgres:// protocol
    DB_URL_WITHOUT_PROTOCOL=${PREDICTION_DATABASE_URL#postgres://}

    # Extract user (everything before first :)
    DB_USER=$(echo $DB_URL_WITHOUT_PROTOCOL | cut -d':' -f1)

    # Extract host:port/db part (everything after last @)
    HOST_PORT_DB=$(echo $DB_URL_WITHOUT_PROTOCOL | sed 's/.*@//')
    DB_HOST=$(echo $HOST_PORT_DB | cut -d':' -f1)
    DB_PORT=$(echo $HOST_PORT_DB | cut -d':' -f2 | cut -d'/' -f1)
    DB_NAME=$(echo $HOST_PORT_DB | cut -d'/' -f2)

    # Extract password (everything between first : and last @)
    DB_PASS_ENCODED=$(echo $DB_URL_WITHOUT_PROTOCOL | sed "s/^$DB_USER://" | sed 's/@[^@]*$//')

    # URL decode the password (handle %40 -> @ and other common encodings)
    DB_PASS=$(echo "$DB_PASS_ENCODED" | sed 's/%40/@/g' | sed 's/%20/ /g' | sed 's/%21/!/g')

    echo "🔧 Connection details:"
    echo "  Host: $DB_HOST"
    echo "  Port: $DB_PORT"
    echo "  User: $DB_USER"
    echo "  Database: $DB_NAME"
    echo "  Password: [ENCODED: $DB_PASS_ENCODED] -> [DECODED: $DB_PASS]"

    # Wait for PostgreSQL to be ready
    echo "⏳ Waiting for PostgreSQL to be ready..."
    until pg_isready -h $DB_HOST -p $DB_PORT -U $DB_USER; do
        echo "PostgreSQL is unavailable - sleeping"
        sleep 2
    done

    echo "✅ PostgreSQL is ready!"

    # Ensure database exists (should be created by wren-ui-latest)
    echo "🔍 Checking if database '$DB_NAME' exists..."
    if PGPASSWORD=$DB_PASS psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d postgres -tc "SELECT 1 FROM pg_database WHERE datname = '$DB_NAME'" | grep -q 1; then
        echo "✅ Database '$DB_NAME' is available!"
    else
        echo "❌ Database '$DB_NAME' not found!"
        echo "❌ Ensure wren-ui-latest has created the karya-internal database"
        exit 1
    fi

    # Run prediction service migrations using parsed connection details
    echo "🔄 Running KDAPT prediction table migrations..."
    if python migrations/run_migrations.py --host "$DB_HOST" --port "$DB_PORT" --user "$DB_USER" --password "$DB_PASS" --database "$DB_NAME" --verbose; then
        echo "✅ KDAPT prediction migrations completed successfully!"
    else
        echo "❌ KDAPT prediction migrations failed!"
        exit 1
    fi
else
    echo "⚠️  PREDICTION_DATABASE_URL not set, skipping migration checks"
fi

echo "🚀 Starting KDAPT Prediction Service..."
exec python -m src.simple_session_server