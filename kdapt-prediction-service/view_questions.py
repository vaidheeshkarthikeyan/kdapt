#!/usr/bin/env python3
"""
View synced questions from the prediction database
"""

import os
import psycopg2
import json
from datetime import datetime

def view_questions():
    """View all synced questions and their analysis"""

    # Connect to prediction database
    pred_conn = psycopg2.connect(
        host="localhost",
        port=7432,
        database="kdapt_predictions",
        user="prediction_service",
        password=os.environ["PREDICTION_DB_PASSWORD"]
    )

    pred_cur = pred_conn.cursor()

    print("📋 KDAPT Prediction Service - Question Analysis")
    print("=" * 70)

    try:
        # Get all questions with analysis
        pred_cur.execute("""
            SELECT
                analysis_id,
                wren_query_id,
                original_question,
                prediction_potential,
                prediction_reasoning,
                suggested_prediction_type,
                sql_query,
                database_tables,
                time_columns,
                numeric_columns,
                analysis_status,
                created_at
            FROM wren_question_analysis
            ORDER BY
                CASE prediction_potential
                    WHEN 'high' THEN 1
                    WHEN 'medium' THEN 2
                    ELSE 3
                END,
                created_at DESC
        """)

        questions = pred_cur.fetchall()

        if not questions:
            print("🔍 No questions found. Run sync_wren_questions.py first.")
            return

        print(f"📊 Found {len(questions)} analyzed questions")
        print()

        for i, question in enumerate(questions, 1):
            (analysis_id, wren_query_id, original_question, prediction_potential,
             prediction_reasoning, suggested_prediction_type, sql_query,
             database_tables, time_columns, numeric_columns, analysis_status, created_at) = question

            # Color coding for potential
            potential_emoji = {
                'high': '🚀',
                'medium': '📈',
                'low': '📊'
            }.get(prediction_potential, '❓')

            print(f"{potential_emoji} QUESTION #{i}")
            print(f"   ID: {analysis_id}")
            print(f"   Question: {original_question}")
            print(f"   Potential: {prediction_potential.upper()} - {prediction_reasoning}")
            print(f"   Type: {suggested_prediction_type}")
            print(f"   Status: {analysis_status}")

            if database_tables:
                print(f"   Tables: {', '.join(database_tables)}")

            if time_columns:
                print(f"   Time Columns: {', '.join(time_columns)}")

            if numeric_columns:
                print(f"   Numeric Columns: {', '.join(numeric_columns)}")

            if sql_query:
                sql_preview = sql_query[:100] + "..." if len(sql_query) > 100 else sql_query
                print(f"   SQL: {sql_preview}")

            print(f"   Created: {created_at.strftime('%Y-%m-%d %H:%M')}")
            print("   " + "-" * 60)
            print()

        # Summary statistics
        pred_cur.execute("""
            SELECT
                prediction_potential,
                COUNT(*) as count,
                ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM wren_question_analysis), 1) as percentage
            FROM wren_question_analysis
            GROUP BY prediction_potential
            ORDER BY
                CASE prediction_potential
                    WHEN 'high' THEN 1
                    WHEN 'medium' THEN 2
                    ELSE 3
                END
        """)

        summary = pred_cur.fetchall()
        print("\n📈 PREDICTION POTENTIAL SUMMARY")
        print("=" * 40)
        for potential, count, percentage in summary:
            emoji = {'high': '🚀', 'medium': '📈', 'low': '📊'}.get(potential, '❓')
            print(f"{emoji} {potential.title():8}: {count:2} questions ({percentage}%)")

        # Show actionable opportunities
        pred_cur.execute("""
            SELECT COUNT(*)
            FROM wren_question_analysis
            WHERE prediction_potential IN ('high', 'medium')
              AND analysis_status = 'analyzed'
              AND associated_session_id IS NULL
        """)

        actionable = pred_cur.fetchone()[0]
        if actionable > 0:
            print(f"\n🎯 READY FOR PREDICTION ANALYSIS: {actionable} questions")
            print("   These questions can be converted to prediction sessions!")

    except Exception as e:
        print(f"❌ Error viewing questions: {e}")

    finally:
        pred_cur.close()
        pred_conn.close()

if __name__ == "__main__":
    view_questions()