#!/usr/bin/env python3
"""
Create a client database with POS data for KDAPT demonstration
"""

import psycopg2
import pandas as pd
import os
from datetime import datetime
import numpy as np

def create_client_database():
    """Create client database schema and load POS data"""

    # Database connection
    conn = psycopg2.connect(
        host="localhost",
        port=7432,
        database="kdapt",
        user="wrenai",
        password=os.environ["DB_PASSWORD"]
    )
    cur = conn.cursor()

    print("🏗️  Creating client database schema...")

    try:
        # Create client schema
        cur.execute("CREATE SCHEMA IF NOT EXISTS client_retail")

        # Create POS sales table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS client_retail.pos_sales (
                id SERIAL PRIMARY KEY,
                report_date DATE NOT NULL,
                customer_code VARCHAR(100),
                country VARCHAR(50),
                sku VARCHAR(100),
                customer_sku VARCHAR(100),
                sales_type VARCHAR(50),
                sales_channel VARCHAR(50),
                store_id VARCHAR(100),
                store_count INTEGER,
                on_hand_unit INTEGER,
                on_order_unit INTEGER,
                currency VARCHAR(10),
                selling_price DECIMAL(10,2),
                sales_units INTEGER,
                sales_revenue DECIMAL(12,2),
                return_units INTEGER,
                returns_revenue DECIMAL(12,2),
                in_stock INTEGER,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)

        # Create indices for better query performance
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_pos_sales_date
            ON client_retail.pos_sales (report_date)
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_pos_sales_sku
            ON client_retail.pos_sales (sku)
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_pos_sales_country
            ON client_retail.pos_sales (country)
        """)

        # Create aggregated views for common queries
        cur.execute("""
            CREATE OR REPLACE VIEW client_retail.daily_sales AS
            SELECT
                report_date,
                country,
                sales_channel,
                COUNT(*) as transaction_count,
                SUM(sales_units) as total_units_sold,
                SUM(sales_revenue) as total_revenue,
                SUM(return_units) as total_returns,
                SUM(returns_revenue) as total_return_revenue,
                SUM(sales_revenue) - SUM(returns_revenue) as net_revenue,
                AVG(selling_price) as avg_selling_price,
                COUNT(DISTINCT sku) as unique_skus
            FROM client_retail.pos_sales
            GROUP BY report_date, country, sales_channel
            ORDER BY report_date
        """)

        cur.execute("""
            CREATE OR REPLACE VIEW client_retail.monthly_sales AS
            SELECT
                DATE_TRUNC('month', report_date) as month,
                country,
                SUM(sales_units) as monthly_units,
                SUM(sales_revenue) as monthly_revenue,
                SUM(sales_revenue) - SUM(returns_revenue) as monthly_net_revenue,
                COUNT(DISTINCT sku) as unique_skus,
                AVG(selling_price) as avg_price
            FROM client_retail.pos_sales
            GROUP BY DATE_TRUNC('month', report_date), country
            ORDER BY month, country
        """)

        cur.execute("""
            CREATE OR REPLACE VIEW client_retail.product_performance AS
            SELECT
                sku,
                customer_sku,
                sales_channel,
                SUM(sales_units) as total_units_sold,
                SUM(sales_revenue) as total_revenue,
                COUNT(DISTINCT report_date) as sales_days,
                AVG(selling_price) as avg_price,
                MAX(report_date) as last_sale_date,
                MIN(report_date) as first_sale_date
            FROM client_retail.pos_sales
            WHERE sales_units > 0
            GROUP BY sku, customer_sku, sales_channel
            ORDER BY total_revenue DESC
        """)

        conn.commit()
        print("✅ Client database schema created successfully")

        # Load POS data
        print("📊 Loading POS data...")
        load_pos_data(cur, conn)

        print("🎯 Creating sample project and connections...")
        create_project_connection(cur, conn)

        print("🎉 Client database setup complete!")

    except Exception as e:
        print(f"❌ Error creating client database: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def load_pos_data(cur, conn):
    """Load POS data from Excel files"""

    files = [
        '/Users/prashant/Downloads/POS Data May-Aug 2024.xlsx',
        '/Users/prashant/Downloads/POS Data Jan-Apr 2023.xlsx',
        '/Users/prashant/Downloads/POS Data Aug-Oct 2023.xlsx'
    ]

    total_rows = 0

    for file_path in files:
        if os.path.exists(file_path):
            print(f"  📄 Loading {os.path.basename(file_path)}...")

            # Read Excel file (limit rows for demo to avoid memory issues)
            print(f"    Reading file...")
            df = pd.read_excel(file_path, nrows=10000)  # Limit to 10K rows per file for demo

            # Clean column names
            df.columns = [
                'report_date', 'customer_code', 'country', 'sku', 'customer_sku',
                'sales_type', 'sales_channel', 'store_id', 'store_count',
                'on_hand_unit', 'on_order_unit', 'currency', 'selling_price',
                'sales_units', 'sales_revenue', 'return_units', 'returns_revenue', 'in_stock'
            ]

            # Clean and convert data
            df['report_date'] = pd.to_datetime(df['report_date'], errors='coerce')
            df = df.dropna(subset=['report_date'])

            # Fill NaN values
            df = df.fillna({
                'customer_code': 'Unknown',
                'country': 'Unknown',
                'sku': 'Unknown',
                'customer_sku': 'Unknown',
                'sales_type': 'Unknown',
                'sales_channel': 'Unknown',
                'store_id': 'Unknown',
                'store_count': 0,
                'on_hand_unit': 0,
                'on_order_unit': 0,
                'currency': 'USD',
                'selling_price': 0,
                'sales_units': 0,
                'sales_revenue': 0,
                'return_units': 0,
                'returns_revenue': 0,
                'in_stock': 0
            })

            print(f"    Processing {len(df)} rows...")

            # Insert data in batches
            insert_query = """
                INSERT INTO client_retail.pos_sales (
                    report_date, customer_code, country, sku, customer_sku,
                    sales_type, sales_channel, store_id, store_count,
                    on_hand_unit, on_order_unit, currency, selling_price,
                    sales_units, sales_revenue, return_units, returns_revenue, in_stock
                ) VALUES %s
            """

            # Prepare data for insertion
            values = []
            for _, row in df.iterrows():
                values.append((
                    row['report_date'], row['customer_code'], row['country'],
                    row['sku'], row['customer_sku'], row['sales_type'],
                    row['sales_channel'], row['store_id'], row['store_count'],
                    row['on_hand_unit'], row['on_order_unit'], row['currency'],
                    row['selling_price'], row['sales_units'], row['sales_revenue'],
                    row['return_units'], row['returns_revenue'], row['in_stock']
                ))

            # Use execute_values for batch insert
            from psycopg2.extras import execute_values
            execute_values(cur, insert_query, values, template=None, page_size=1000)

            conn.commit()
            total_rows += len(df)
            print(f"    Loaded {len(df)} rows from {os.path.basename(file_path)}")

        else:
            print(f"  ⚠️  File not found: {file_path}")

    print(f"✅ Loaded {total_rows} rows of POS data")

    # Show sample statistics
    cur.execute("""
        SELECT
            MIN(report_date) as earliest_date,
            MAX(report_date) as latest_date,
            COUNT(*) as total_records,
            COUNT(DISTINCT country) as countries,
            COUNT(DISTINCT sku) as unique_skus,
            SUM(sales_revenue) as total_revenue
        FROM client_retail.pos_sales
    """)

    stats = cur.fetchone()
    print(f"📊 Data Statistics:")
    print(f"   Date range: {stats[0]} to {stats[1]}")
    print(f"   Total records: {stats[2]:,}")
    print(f"   Countries: {stats[3]}")
    print(f"   Unique SKUs: {stats[4]:,}")
    print(f"   Total revenue: ${stats[5]:,.2f}")


def create_project_connection(cur, conn):
    """Create project and database connection for jagan user"""

    # Create a retail analytics project
    cur.execute("""
        INSERT INTO ui.project (name, description, type, created_by)
        VALUES ('Retail POS Analytics', 'Point of Sale data analysis and forecasting', 'MODELING', 1)
        ON CONFLICT DO NOTHING
        RETURNING id
    """)

    result = cur.fetchone()
    if result:
        project_id = result[0]
        print(f"✅ Created project with ID: {project_id}")
    else:
        # Get existing project
        cur.execute("""
            SELECT id FROM ui.project
            WHERE name = 'Retail POS Analytics'
        """)
        project_id = cur.fetchone()[0]
        print(f"✅ Using existing project ID: {project_id}")

    # Create database connection metadata (this would typically be done through KDAPT UI)
    # For now, we'll just ensure the data is available for queries

    # Create some sample questions that would be generated through Wren-UI
    sample_questions = [
        {
            'question': 'What are the monthly sales trends for the last year?',
            'sql': '''
                SELECT
                    DATE_TRUNC('month', report_date) as month,
                    SUM(sales_revenue) as monthly_revenue,
                    SUM(sales_units) as monthly_units,
                    COUNT(DISTINCT sku) as unique_products
                FROM client_retail.pos_sales
                WHERE report_date >= CURRENT_DATE - INTERVAL '1 year'
                GROUP BY DATE_TRUNC('month', report_date)
                ORDER BY month
            '''
        },
        {
            'question': 'How did sales performance vary by country over time?',
            'sql': '''
                SELECT
                    country,
                    DATE_TRUNC('month', report_date) as month,
                    SUM(sales_revenue) as revenue,
                    SUM(sales_units) as units_sold
                FROM client_retail.pos_sales
                WHERE report_date >= CURRENT_DATE - INTERVAL '18 months'
                GROUP BY country, DATE_TRUNC('month', report_date)
                ORDER BY month, country
            '''
        },
        {
            'question': 'What are the weekly sales patterns for different sales channels?',
            'sql': '''
                SELECT
                    sales_channel,
                    DATE_TRUNC('week', report_date) as week,
                    SUM(sales_revenue) as weekly_revenue,
                    AVG(selling_price) as avg_price
                FROM client_retail.pos_sales
                WHERE report_date >= CURRENT_DATE - INTERVAL '6 months'
                GROUP BY sales_channel, DATE_TRUNC('week', report_date)
                ORDER BY week, sales_channel
            '''
        },
        {
            'question': 'How do product returns correlate with sales volume?',
            'sql': '''
                SELECT
                    sku,
                    SUM(sales_units) as total_sales,
                    SUM(return_units) as total_returns,
                    CASE
                        WHEN SUM(sales_units) > 0
                        THEN (SUM(return_units)::float / SUM(sales_units)::float) * 100
                        ELSE 0
                    END as return_rate,
                    SUM(sales_revenue) as total_revenue
                FROM client_retail.pos_sales
                GROUP BY sku
                HAVING SUM(sales_units) > 10
                ORDER BY return_rate DESC
            '''
        },
        {
            'question': 'What is the daily revenue trend for the last 3 months?',
            'sql': '''
                SELECT
                    report_date,
                    SUM(sales_revenue) as daily_revenue,
                    SUM(sales_units) as daily_units,
                    COUNT(DISTINCT sku) as products_sold
                FROM client_retail.pos_sales
                WHERE report_date >= CURRENT_DATE - INTERVAL '3 months'
                GROUP BY report_date
                ORDER BY report_date
            '''
        }
    ]

    # Insert sample questions
    for q in sample_questions:
        cur.execute("""
            INSERT INTO ui.ask (
                project_id, question, sql, status, response, created_by, created_at
            ) VALUES (%s, %s, %s, 'completed', %s, 1, NOW() - INTERVAL '%s days')
            ON CONFLICT DO NOTHING
        """, (
            project_id,
            q['question'],
            q['sql'],
            '{"success": true, "rows": 50}',
            np.random.randint(1, 30)  # Random days in the past
        ))

    conn.commit()
    print(f"✅ Created {len(sample_questions)} sample analytics questions")


if __name__ == "__main__":
    create_client_database()