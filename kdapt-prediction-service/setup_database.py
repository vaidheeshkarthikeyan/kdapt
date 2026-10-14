#!/usr/bin/env python3
"""
Database setup script for KDAPT Prediction Service
Initializes the prediction service database schema
"""

import asyncio
import asyncpg
import os
import sys
from pathlib import Path


async def setup_database():
    """Set up the prediction service database"""

    # Database connection parameters
    POSTGRES_HOST = os.getenv('POSTGRES_HOST', 'postgres-kdapt')
    POSTGRES_PORT = os.getenv('POSTGRES_PORT', '5432')
    POSTGRES_USER = os.getenv('POSTGRES_USER', 'wrenai')
    POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
    POSTGRES_DB = os.getenv('POSTGRES_DB', 'karya-internal')

    print("🔧 Setting up KDAPT Prediction Service Database...")
    print(f"📍 Connecting to: {POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}")

    try:
        # Connect to the main database
        conn = await asyncpg.connect(
            host=POSTGRES_HOST,
            port=POSTGRES_PORT,
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD,
            database=POSTGRES_DB
        )

        print("✅ Connected to PostgreSQL successfully")

        # Read the SQL schema file
        schema_file = Path(__file__).parent / 'init_prediction_db.sql'

        if not schema_file.exists():
            print(f"❌ Schema file not found: {schema_file}")
            return False

        print("📄 Reading schema file...")
        schema_sql = schema_file.read_text()

        # Split the SQL into individual statements
        # Remove comments and empty lines for cleaner execution
        statements = []
        current_statement = []

        for line in schema_sql.split('\n'):
            line = line.strip()

            # Skip empty lines and comments
            if not line or line.startswith('--') or line.startswith('\\'):
                continue

            current_statement.append(line)

            # If line ends with semicolon, we have a complete statement
            if line.endswith(';'):
                stmt = ' '.join(current_statement)
                if stmt.strip():
                    statements.append(stmt)
                current_statement = []

        # Add any remaining statement
        if current_statement:
            stmt = ' '.join(current_statement)
            if stmt.strip():
                statements.append(stmt)

        print(f"🔨 Executing {len(statements)} SQL statements...")

        # Execute each statement
        for i, statement in enumerate(statements, 1):
            try:
                await conn.execute(statement)
                print(f"  ✅ Statement {i} executed successfully")
            except Exception as e:
                # Some statements might fail if objects already exist - that's OK
                if "already exists" in str(e) or "does not exist" in str(e):
                    print(f"  ℹ️  Statement {i} skipped (already exists): {str(e)[:100]}...")
                else:
                    print(f"  ⚠️  Statement {i} failed: {e}")

        # Verify the setup
        print("\n🔍 Verifying database setup...")

        # Check if schema exists
        schema_exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name = 'prediction')"
        )

        if schema_exists:
            print("  ✅ Prediction schema created")

            # Check tables
            tables = await conn.fetch(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'prediction'"
            )

            print(f"  ✅ Tables created: {[t['table_name'] for t in tables]}")

            # Check sample data
            question_count = await conn.fetchval(
                "SELECT COUNT(*) FROM prediction.preprocessed_questions"
            )

            print(f"  ✅ Sample questions: {question_count}")

        else:
            print("  ❌ Prediction schema not found")
            return False

        await conn.close()
        print("\n🎉 Database setup completed successfully!")
        return True

    except Exception as e:
        print(f"\n❌ Database setup failed: {e}")
        return False


async def check_connection():
    """Check if we can connect to the database"""

    POSTGRES_HOST = os.getenv('POSTGRES_HOST', 'postgres-kdapt')
    POSTGRES_PORT = os.getenv('POSTGRES_PORT', '5432')
    POSTGRES_USER = os.getenv('POSTGRES_USER', 'wrenai')
    POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
    POSTGRES_DB = os.getenv('POSTGRES_DB', 'karya-internal')

    try:
        conn = await asyncpg.connect(
            host=POSTGRES_HOST,
            port=POSTGRES_PORT,
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD,
            database=POSTGRES_DB
        )

        # Test basic query
        result = await conn.fetchval("SELECT version()")
        print(f"✅ Database connection test successful")
        print(f"📊 PostgreSQL version: {result[:50]}...")

        await conn.close()
        return True

    except Exception as e:
        print(f"❌ Database connection test failed: {e}")
        return False


if __name__ == "__main__":
    print("🚀 KDAPT Prediction Service Database Setup")
    print("=" * 50)

    if len(sys.argv) > 1 and sys.argv[1] == "check":
        print("🔍 Checking database connection...")
        success = asyncio.run(check_connection())
    else:
        print("🔧 Setting up database schema...")
        success = asyncio.run(setup_database())

    if success:
        print("\n✅ Setup completed successfully!")
        sys.exit(0)
    else:
        print("\n❌ Setup failed!")
        sys.exit(1)