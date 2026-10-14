#!/usr/bin/env python3
"""
Sync WrenAI questions from karya-internal database to kdapt_predictions database
"""

import os
import psycopg2
import json
import uuid
from datetime import datetime
import re

def extract_sql_from_detail(detail_json):
    """Extract SQL query from WrenAI detail JSON"""
    if not detail_json:
        return None

    try:
        detail = json.loads(detail_json) if isinstance(detail_json, str) else detail_json

        if 'response' in detail and detail['response']:
            # Get first response SQL
            if len(detail['response']) > 0 and 'sql' in detail['response'][0]:
                return detail['response'][0]['sql']

        return None
    except:
        return None

def extract_tables_from_sql(sql):
    """Extract table names from SQL query"""
    if not sql:
        return []

    # Simple regex to find table names after FROM/JOIN
    table_pattern = r'(?:FROM|JOIN)\s+["`]?(\w+)["`]?'
    tables = re.findall(table_pattern, sql, re.IGNORECASE)

    # Clean up and deduplicate
    return list(set([table.strip() for table in tables if table]))

def analyze_prediction_potential(question, sql, tables):
    """Analyze if a question has prediction potential"""
    question_lower = question.lower()

    # High potential keywords
    high_keywords = ['forecast', 'predict', 'trend', 'future', 'next', 'growth', 'decline', 'projection']
    # Medium potential keywords
    medium_keywords = ['monthly', 'daily', 'weekly', 'over time', 'time series', 'seasonal', 'pattern']
    # Time-related indicators
    time_keywords = ['date', 'time', 'month', 'day', 'week', 'year', 'period']

    # Check for high potential
    if any(keyword in question_lower for keyword in high_keywords):
        return 'high', f"Question contains prediction keywords: {[k for k in high_keywords if k in question_lower]}"

    # Check for medium potential (time-based analysis)
    if any(keyword in question_lower for keyword in medium_keywords):
        return 'medium', f"Question appears to be time-based analysis: {[k for k in medium_keywords if k in question_lower]}"

    # Check SQL for time-based patterns
    if sql:
        sql_lower = sql.lower()
        if any(keyword in sql_lower for keyword in time_keywords):
            return 'medium', f"SQL query contains time-based columns: {[k for k in time_keywords if k in sql_lower]}"

    return 'low', "No strong prediction indicators found"

def sync_questions():
    """Sync questions from WrenAI to prediction database"""

    # Connect to source database (WrenAI)
    wren_conn = psycopg2.connect(
        host="localhost",
        port=7432,
        database="karya-internal",
        user="wrenai",
        password=os.environ["DB_PASSWORD"]
    )

    # Connect to prediction database
    pred_conn = psycopg2.connect(
        host="localhost",
        port=7432,
        database="kdapt_predictions",
        user="prediction_service",
        password=os.environ["PREDICTION_DB_PASSWORD"]
    )

    wren_cur = wren_conn.cursor()
    pred_cur = pred_conn.cursor()

    print("🔄 KDAPT Prediction Service - Question Sync")
    print("=" * 50)

    try:
        # First, ensure wren_query_id column can handle text values
        try:
            pred_cur.execute("ALTER TABLE wren_question_analysis ALTER COLUMN wren_query_id TYPE TEXT;")
            pred_conn.commit()
            print("✅ Updated wren_query_id column to TEXT type")
        except Exception as e:
            pred_conn.rollback()  # Rollback failed transaction
            if "owner" in str(e) or "permission" in str(e):
                print("ℹ️  Skipping schema update - insufficient permissions (continuing with existing schema)")
            else:
                print(f"ℹ️  Schema update skipped: {e}")

        # Reset cursor after schema attempts
        pred_cur.close()
        pred_cur = pred_conn.cursor()
        # Get questions from WrenAI - focus on asking_task with proper ID correlation
        wren_cur.execute("""
            SELECT
                at.id as asking_task_id,
                at.query_id,
                at.question,
                at.detail::text,
                at.thread_id,
                at.thread_response_id,
                at.created_at,
                at.updated_at,
                tr.sql as sql_from_response,
                'asking_task' as source
            FROM asking_task at
            LEFT JOIN thread_response tr ON tr.id = at.thread_response_id
            ORDER BY at.created_at DESC
        """)

        questions = wren_cur.fetchall()
        print(f"📥 Found {len(questions)} questions in WrenAI database")

        synced_count = 0
        skipped_count = 0

        for question in questions:
            asking_task_id, query_id, question_text, detail, thread_id, thread_response_id, created_at, updated_at, sql_from_response, source = question

            # Check if already synced by asking_task_id
            pred_cur.execute(
                "SELECT analysis_id FROM wren_question_analysis WHERE asking_task_id = %s",
                (asking_task_id,)
            )

            if pred_cur.fetchone():
                skipped_count += 1
                continue

            # Extract SQL - prefer from thread_response, fallback to detail
            sql = sql_from_response or extract_sql_from_detail(detail)
            tables = extract_tables_from_sql(sql)
            potential, reasoning = analyze_prediction_potential(question_text, sql, tables)

            # Estimate data characteristics
            numeric_cols = []
            time_cols = []
            if sql:
                # Simple heuristics for column detection
                if 'date' in sql.lower() or 'time' in sql.lower():
                    time_cols.append('detected_time_column')
                if 'count' in sql.lower() or 'sum' in sql.lower() or 'avg' in sql.lower():
                    numeric_cols.append('detected_numeric_column')

            # Insert into prediction database
            pred_cur.execute("""
                INSERT INTO wren_question_analysis (
                    wren_query_id,
                    wren_thread_id,
                    asking_task_id,
                    thread_response_id,
                    original_question,
                    question_status,
                    sql_query,
                    database_tables,
                    prediction_potential,
                    prediction_reasoning,
                    suggested_prediction_type,
                    time_columns,
                    numeric_columns,
                    analysis_status,
                    created_at,
                    updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            """, (
                str(query_id),
                thread_id,
                asking_task_id,
                thread_response_id,
                question_text,
                'analyzed',  # Status from WrenAI
                sql,
                tables,
                potential,
                reasoning,
                'time_series' if potential in ['high', 'medium'] else 'analysis',
                time_cols,
                numeric_cols,
                'analyzed',
                created_at,
                updated_at
            ))

            synced_count += 1

            print(f"✅ Synced [{source}]: {question_text[:60]}... (Potential: {potential})")

        pred_conn.commit()

        print("\n📊 Sync Summary:")
        print(f"  ✅ Synced: {synced_count} new questions")
        print(f"  ⏭️  Skipped: {skipped_count} existing questions")
        print(f"  📁 Total: {len(questions)} questions processed")

        # Show prediction opportunities
        pred_cur.execute("""
            SELECT
                prediction_potential,
                COUNT(*) as count
            FROM wren_question_analysis
            GROUP BY prediction_potential
            ORDER BY
                CASE prediction_potential
                    WHEN 'high' THEN 1
                    WHEN 'medium' THEN 2
                    ELSE 3
                END
        """)

        opportunities = pred_cur.fetchall()
        print("\n🎯 Prediction Opportunities:")
        for potential, count in opportunities:
            emoji = "🚀" if potential == "high" else "📈" if potential == "medium" else "📊"
            print(f"  {emoji} {potential.title()}: {count} questions")

        # Show recent high-potential questions
        pred_cur.execute("""
            SELECT
                original_question,
                prediction_potential,
                suggested_prediction_type
            FROM wren_question_analysis
            WHERE prediction_potential IN ('high', 'medium')
            ORDER BY created_at DESC
            LIMIT 5
        """)

        recent_opportunities = pred_cur.fetchall()
        if recent_opportunities:
            print("\n🔥 Recent Prediction Opportunities:")
            for question, potential, pred_type in recent_opportunities:
                emoji = "🚀" if potential == "high" else "📈"
                print(f"  {emoji} [{pred_type}] {question[:80]}...")

    except Exception as e:
        print(f"❌ Error during sync: {e}")
        pred_conn.rollback()
        raise

    finally:
        wren_cur.close()
        pred_cur.close()
        wren_conn.close()
        pred_conn.close()

if __name__ == "__main__":
    sync_questions()