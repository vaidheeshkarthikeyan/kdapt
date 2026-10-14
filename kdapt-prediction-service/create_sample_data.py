#!/usr/bin/env python3
"""
Script to create sample data for testing the question preprocessing system
"""

import os
import asyncio
import asyncpg
import json
from datetime import datetime, timedelta

# Sample Wren-UI questions that would be suitable for prediction
SAMPLE_QUESTIONS = [
    {
        "question": "What were the sales trends for the last 6 months?",
        "sql": """
            SELECT
                DATE_TRUNC('month', order_date) as month,
                SUM(total_amount) as monthly_sales
            FROM sales_orders
            WHERE order_date >= CURRENT_DATE - INTERVAL '6 months'
            GROUP BY DATE_TRUNC('month', order_date)
            ORDER BY month
        """,
        "response": {"success": True, "rows": 6}
    },
    {
        "question": "How did customer acquisition grow quarterly this year?",
        "sql": """
            SELECT
                DATE_TRUNC('quarter', created_at) as quarter,
                COUNT(*) as new_customers
            FROM customers
            WHERE created_at >= DATE_TRUNC('year', CURRENT_DATE)
            GROUP BY DATE_TRUNC('quarter', created_at)
            ORDER BY quarter
        """,
        "response": {"success": True, "rows": 4}
    },
    {
        "question": "What was the daily revenue pattern last month?",
        "sql": """
            SELECT
                DATE(order_date) as day,
                SUM(total_amount) as daily_revenue
            FROM sales_orders
            WHERE order_date >= DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')
            AND order_date < DATE_TRUNC('month', CURRENT_DATE)
            GROUP BY DATE(order_date)
            ORDER BY day
        """,
        "response": {"success": True, "rows": 31}
    },
    {
        "question": "Show me user engagement trends over the past year",
        "sql": """
            SELECT
                DATE_TRUNC('month', login_date) as month,
                COUNT(DISTINCT user_id) as active_users,
                AVG(session_duration) as avg_session_duration
            FROM user_sessions
            WHERE login_date >= CURRENT_DATE - INTERVAL '1 year'
            GROUP BY DATE_TRUNC('month', login_date)
            ORDER BY month
        """,
        "response": {"success": True, "rows": 12}
    },
    {
        "question": "What's the weekly product performance breakdown?",
        "sql": """
            SELECT
                DATE_TRUNC('week', order_date) as week,
                product_category,
                SUM(quantity) as units_sold,
                SUM(total_amount) as revenue
            FROM sales_orders s
            JOIN products p ON s.product_id = p.id
            WHERE order_date >= CURRENT_DATE - INTERVAL '3 months'
            GROUP BY DATE_TRUNC('week', order_date), product_category
            ORDER BY week, revenue DESC
        """,
        "response": {"success": True, "rows": 48}
    },
    {
        "question": "How has our conversion rate changed month over month?",
        "sql": """
            SELECT
                DATE_TRUNC('month', visit_date) as month,
                COUNT(*) as total_visits,
                COUNT(CASE WHEN converted = true THEN 1 END) as conversions,
                COUNT(CASE WHEN converted = true THEN 1 END)::float / COUNT(*) as conversion_rate
            FROM website_visits
            WHERE visit_date >= CURRENT_DATE - INTERVAL '1 year'
            GROUP BY DATE_TRUNC('month', visit_date)
            ORDER BY month
        """,
        "response": {"success": True, "rows": 12}
    }
]

# Non-temporal questions that should not be suitable for prediction
NON_TEMPORAL_QUESTIONS = [
    {
        "question": "List all active customers",
        "sql": "SELECT * FROM customers WHERE status = 'active'",
        "response": {"success": True, "rows": 150}
    },
    {
        "question": "What are the top 10 products by revenue?",
        "sql": """
            SELECT product_name, SUM(total_amount) as revenue
            FROM sales_orders s
            JOIN products p ON s.product_id = p.id
            GROUP BY product_name
            ORDER BY revenue DESC
            LIMIT 10
        """,
        "response": {"success": True, "rows": 10}
    }
]

async def create_sample_data():
    """Create sample questions in the database for testing"""

    # Database connection
    conn = await asyncpg.connect(f"postgres://wrenai:{os.environ['DB_PASSWORD']}@localhost:7432/kdapt")

    try:
        # Create a sample project first
        project_id = await conn.fetchval("""
            INSERT INTO ui.project (name, description, type, created_by)
            VALUES ('Sample Analytics Project', 'Test project for prediction analysis', 'MODELING', 1)
            RETURNING id
        """)

        print(f"Created sample project with ID: {project_id}")

        # Insert temporal questions (suitable for prediction)
        for i, question_data in enumerate(SAMPLE_QUESTIONS):
            ask_id = await conn.fetchval("""
                INSERT INTO ui.ask (
                    project_id, question, sql, status, response, created_by, created_at
                ) VALUES ($1, $2, $3, 'completed', $4, 1, $5)
                RETURNING id
            """,
            project_id,
            question_data['question'],
            question_data['sql'],
            json.dumps(question_data['response']),
            datetime.now() - timedelta(days=30-i*3)  # Spread over last 30 days
            )

            print(f"Created ask question {ask_id}: {question_data['question'][:50]}...")

        # Insert non-temporal questions (should not be suitable for prediction)
        for i, question_data in enumerate(NON_TEMPORAL_QUESTIONS):
            ask_id = await conn.fetchval("""
                INSERT INTO ui.ask (
                    project_id, question, sql, status, response, created_by, created_at
                ) VALUES ($1, $2, $3, 'completed', $4, 1, $5)
                RETURNING id
            """,
            project_id,
            question_data['question'],
            question_data['sql'],
            json.dumps(question_data['response']),
            datetime.now() - timedelta(days=5-i)
            )

            print(f"Created non-temporal ask question {ask_id}: {question_data['question'][:50]}...")

        # Create some thread responses as well
        thread_id = await conn.fetchval("""
            INSERT INTO ui.thread (summary, project_id, created_by)
            VALUES ('Sales Analysis Thread', $1, 1)
            RETURNING id
        """, project_id)

        # Add thread responses
        thread_questions = [
            {
                "question": "Can you show me the trend in monthly recurring revenue?",
                "sql": """
                    SELECT
                        DATE_TRUNC('month', subscription_date) as month,
                        SUM(monthly_fee) as mrr
                    FROM subscriptions
                    WHERE status = 'active'
                    AND subscription_date >= CURRENT_DATE - INTERVAL '2 years'
                    GROUP BY DATE_TRUNC('month', subscription_date)
                    ORDER BY month
                """,
                "summary": "Monthly recurring revenue shows steady growth"
            },
            {
                "question": "What's the churn rate trend by quarter?",
                "sql": """
                    SELECT
                        DATE_TRUNC('quarter', cancelled_date) as quarter,
                        COUNT(*) as churned_customers,
                        COUNT(*) / LAG(COUNT(*)) OVER (ORDER BY DATE_TRUNC('quarter', cancelled_date)) as churn_rate
                    FROM subscriptions
                    WHERE cancelled_date IS NOT NULL
                    AND cancelled_date >= CURRENT_DATE - INTERVAL '2 years'
                    GROUP BY DATE_TRUNC('quarter', cancelled_date)
                    ORDER BY quarter
                """,
                "summary": "Quarterly churn analysis"
            }
        ]

        for question_data in thread_questions:
            response_id = await conn.fetchval("""
                INSERT INTO ui.thread_response (
                    thread_id, question, sql, summary, status, created_at
                ) VALUES ($1, $2, $3, $4, 'completed', $5)
                RETURNING id
            """,
            thread_id,
            question_data['question'],
            question_data['sql'],
            question_data['summary'],
            datetime.now() - timedelta(days=10)
            )

            print(f"Created thread response {response_id}: {question_data['question'][:50]}...")

        print(f"\nSample data created successfully!")
        print(f"Project ID: {project_id}")
        print(f"Thread ID: {thread_id}")
        print(f"Total ask questions: {len(SAMPLE_QUESTIONS) + len(NON_TEMPORAL_QUESTIONS)}")
        print(f"Total thread responses: {len(thread_questions)}")

    except Exception as e:
        print(f"Error creating sample data: {e}")
        raise
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(create_sample_data())