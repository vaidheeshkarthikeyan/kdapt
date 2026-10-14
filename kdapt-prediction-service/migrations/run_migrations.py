#!/usr/bin/env python3
"""
KDAPT Prediction Service Migration Runner
Executes SQL migration files in order for PostgreSQL database setup
"""

import os
import sys
import psycopg2
from psycopg2 import sql
import hashlib
from datetime import datetime
from pathlib import Path
import argparse
import logging
from typing import List, Dict, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class MigrationRunner:
    """Handles database migration execution"""

    def __init__(self, host: str, port: int, user: str, password: str,
                 database: str = 'kdapt'):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
        self.connection = None
        self.cursor = None
        self.migrations_dir = Path(__file__).parent / 'sql'

    def connect(self, use_default_db: bool = False) -> bool:
        """Connect to PostgreSQL database"""
        try:
            db_name = 'postgres' if use_default_db else self.database
            self.connection = psycopg2.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=db_name
            )
            self.connection.autocommit = True
            self.cursor = self.connection.cursor()
            logger.info(f"Connected to PostgreSQL at {self.host}:{self.port}/{db_name}")
            return True
        except psycopg2.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            return False

    def create_database(self) -> bool:
        """Create the kdapt database if it doesn't exist"""
        try:
            # Connect to default postgres database
            if not self.connect(use_default_db=True):
                return False

            # Check if database exists
            self.cursor.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                (self.database,)
            )
            exists = self.cursor.fetchone()

            if not exists:
                # Create database
                self.cursor.execute(
                    sql.SQL("CREATE DATABASE {}").format(
                        sql.Identifier(self.database)
                    )
                )
                logger.info(f"Created database '{self.database}'")
            else:
                logger.info(f"Database '{self.database}' already exists")

            # Close connection to postgres database
            self.close()

            # Reconnect to the target database
            return self.connect(use_default_db=False)

        except psycopg2.Error as e:
            logger.error(f"Failed to create database: {e}")
            return False

    def get_migration_files(self) -> List[Path]:
        """Get sorted list of migration SQL files"""
        if not self.migrations_dir.exists():
            logger.error(f"Migrations directory not found: {self.migrations_dir}")
            return []

        files = sorted(self.migrations_dir.glob('*.sql'))
        return files

    def calculate_checksum(self, content: str) -> str:
        """Calculate MD5 checksum of migration content"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()

    def is_migration_applied(self, migration_name: str, checksum: str) -> bool:
        """Check if a migration has already been applied"""
        try:
            # Check if migration_history table exists
            self.cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = 'migration_history'
                )
            """)
            table_exists = self.cursor.fetchone()[0]

            if not table_exists:
                return False

            # Check if migration is recorded
            self.cursor.execute("""
                SELECT checksum FROM public.migration_history
                WHERE migration_name = %s
            """, (migration_name,))

            result = self.cursor.fetchone()
            if result:
                recorded_checksum = result[0]
                if recorded_checksum and recorded_checksum != checksum:
                    logger.warning(
                        f"Migration {migration_name} checksum mismatch! "
                        f"Applied: {recorded_checksum}, Current: {checksum}"
                    )
                return True
            return False

        except psycopg2.Error as e:
            logger.debug(f"Error checking migration status: {e}")
            return False

    def apply_migration(self, file_path: Path) -> bool:
        """Apply a single migration file"""
        migration_name = file_path.stem

        try:
            # Read migration content
            with open(file_path, 'r') as f:
                content = f.read()

            # Calculate checksum
            checksum = self.calculate_checksum(content)

            # Check if already applied
            if self.is_migration_applied(migration_name, checksum):
                logger.info(f"⏭️  Skipping {migration_name} (already applied)")
                return True

            logger.info(f"🚀 Applying migration: {migration_name}")

            # Execute migration
            self.cursor.execute(content)

            # Update checksum in migration history if table exists
            self.cursor.execute("""
                UPDATE public.migration_history
                SET checksum = %s
                WHERE migration_name = %s
                AND checksum IS NULL
            """, (checksum, migration_name))

            logger.info(f"✅ Successfully applied: {migration_name}")
            return True

        except psycopg2.Error as e:
            logger.error(f"❌ Failed to apply {migration_name}: {e}")
            # Try to rollback if possible
            try:
                self.connection.rollback()
            except:
                pass
            return False
        except Exception as e:
            logger.error(f"❌ Error reading migration file {file_path}: {e}")
            return False

    def run_migrations(self) -> bool:
        """Run all migrations in order"""
        # Create database if needed
        if not self.create_database():
            logger.error("Failed to create/connect to database")
            return False

        # Get migration files
        migration_files = self.get_migration_files()
        if not migration_files:
            logger.warning("No migration files found")
            return True

        logger.info(f"Found {len(migration_files)} migration files")

        # Apply each migration
        success_count = 0
        failed_count = 0

        for file_path in migration_files:
            if self.apply_migration(file_path):
                success_count += 1
            else:
                failed_count += 1
                # Stop on first failure
                logger.error(f"Migration failed, stopping execution")
                break

        # Summary
        logger.info("=" * 50)
        logger.info(f"Migration Summary:")
        logger.info(f"  ✅ Successful: {success_count}")
        logger.info(f"  ❌ Failed: {failed_count}")
        logger.info(f"  📊 Total: {len(migration_files)}")

        return failed_count == 0

    def close(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
            logger.debug("Database connection closed")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Run KDAPT database migrations')
    parser.add_argument('--host', default=os.getenv('POSTGRES_HOST', 'localhost'),
                       help='PostgreSQL host')
    parser.add_argument('--port', type=int, default=int(os.getenv('POSTGRES_PORT', '7432')),
                       help='PostgreSQL port')
    parser.add_argument('--user', default=os.getenv('POSTGRES_USER', 'wrenai'),
                       help='PostgreSQL user')
    parser.add_argument('--password', default=os.getenv('POSTGRES_PASSWORD'),
                       help='PostgreSQL password')
    parser.add_argument('--database', default=os.getenv('POSTGRES_DB', 'kdapt'),
                       help='PostgreSQL database name')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose logging')

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Create runner
    runner = MigrationRunner(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database
    )

    try:
        # Run migrations
        success = runner.run_migrations()
        sys.exit(0 if success else 1)
    finally:
        runner.close()


if __name__ == '__main__':
    main()