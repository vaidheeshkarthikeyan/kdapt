#!/usr/bin/env python3
"""
Demonstrate the KDAPT prediction system functionality by:
1. Connecting directly to the database
2. Creating sample data
3. Running the question processor
4. Showing the full workflow
"""

import os
import psycopg2
import json
from datetime import datetime, timedelta

def demo_prediction_system():
    """Demonstrate the complete prediction system"""

    print("🚀 KDAPT Prediction System Demonstration")
    print("=" * 60)

    # Connect to database (using psycopg2 which is more commonly available)
    try:
        conn = psycopg2.connect(
            host="localhost",
            port=7432,
            database="kdapt",
            user="wrenai",
            password=os.environ["DB_PASSWORD"]
        )
        cur = conn.cursor()
        print("✅ Connected to KDAPT database")

        # Step 1: Show existing database schema
        print(f"\n📊 Step 1: Database Schema Verification")

        # Check if prediction schema exists
        cur.execute("""
            SELECT schema_name FROM information_schema.schemata
            WHERE schema_name = 'prediction'
        """)
        schema_exists = cur.fetchone()

        if schema_exists:
            print("✅ Prediction schema exists")

            # Show tables in prediction schema
            cur.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'prediction'
                ORDER BY table_name
            """)
            tables = cur.fetchall()
            print(f"📋 Tables in prediction schema: {[t[0] for t in tables]}")
        else:
            print("❌ Prediction schema not found - migrations may not have run")
            return

        # Step 2: Create sample data if it doesn't exist
        print(f"\n📝 Step 2: Sample Data Preparation")

        # Check if we have a test project
        cur.execute("SELECT id FROM ui.project LIMIT 1")
        project = cur.fetchone()

        if not project:
            # Create a test project
            cur.execute("""
                INSERT INTO ui.project (name, description, type, created_by)
                VALUES ('Demo Analytics Project', 'Test project for prediction demo', 'MODELING', 1)
                RETURNING id
            """)
            project_id = cur.fetchone()[0]
            print(f"✅ Created demo project with ID: {project_id}")
        else:
            project_id = project[0]
            print(f"✅ Using existing project ID: {project_id}")

        # Create sample questions for analysis
        sample_questions = [
            {
                "question": "What were the monthly sales trends for the last year?",
                "sql": """
                    SELECT
                        DATE_TRUNC('month', order_date) as month,
                        SUM(total_amount) as monthly_sales
                    FROM sales_orders
                    WHERE order_date >= CURRENT_DATE - INTERVAL '1 year'
                    GROUP BY DATE_TRUNC('month', order_date)
                    ORDER BY month
                """,
                "response": {"success": True, "rows": 12}
            },
            {
                "question": "How did user engagement grow over the past quarters?",
                "sql": """
                    SELECT
                        DATE_TRUNC('quarter', login_date) as quarter,
                        COUNT(DISTINCT user_id) as active_users
                    FROM user_sessions
                    WHERE login_date >= CURRENT_DATE - INTERVAL '2 years'
                    GROUP BY DATE_TRUNC('quarter', login_date)
                    ORDER BY quarter
                """,
                "response": {"success": True, "rows": 8}
            }
        ]

        # Insert sample questions
        question_ids = []
        for q in sample_questions:
            cur.execute("""
                INSERT INTO ui.ask (project_id, question, sql, status, response, created_by, created_at)
                VALUES (%s, %s, %s, 'completed', %s, 1, %s)
                ON CONFLICT DO NOTHING
                RETURNING id
            """, (
                project_id,
                q['question'],
                q['sql'],
                json.dumps(q['response']),
                datetime.now() - timedelta(days=5)
            ))
            result = cur.fetchone()
            if result:
                question_ids.append(result[0])
                print(f"✅ Created sample question: {q['question'][:50]}...")

        conn.commit()

        # Step 3: Simulate question processing
        print(f"\n🔍 Step 3: Question Analysis & Processing")

        # Get questions for analysis
        cur.execute("""
            SELECT id, project_id, question, sql, created_at
            FROM ui.ask
            WHERE status = 'completed' AND project_id = %s
            ORDER BY created_at DESC
        """, (project_id,))

        questions = cur.fetchall()
        print(f"Found {len(questions)} questions to analyze")

        # Simulate the temporal analysis logic
        temporal_keywords = [
            'trend', 'trends', 'growth', 'monthly', 'quarterly', 'yearly',
            'last', 'over time', 'past', 'pattern'
        ]

        processed_count = 0
        for q in questions:
            q_id, proj_id, question_text, sql_text, created_at = q

            # Simple temporal scoring
            question_lower = question_text.lower()
            temporal_score = 0.0

            # Check for temporal keywords
            for keyword in temporal_keywords:
                if keyword in question_lower:
                    temporal_score += 0.15

            # Check SQL for temporal patterns
            if sql_text:
                sql_upper = sql_text.upper()
                if 'DATE_TRUNC' in sql_upper:
                    temporal_score += 0.3
                if 'ORDER BY' in sql_upper and 'DATE' in sql_upper:
                    temporal_score += 0.2
                if 'GROUP BY' in sql_upper and 'DATE' in sql_upper:
                    temporal_score += 0.2

            temporal_score = min(temporal_score, 1.0)

            if temporal_score >= 0.3:  # Threshold for prediction suitability
                # Generate prediction question
                if 'sales' in question_lower or 'revenue' in question_lower:
                    pred_question = "Predict future sales/revenue trends based on historical patterns"
                elif 'user' in question_lower or 'engagement' in question_lower:
                    pred_question = "Forecast user engagement growth patterns"
                else:
                    pred_question = f"Generate predictions based on: {question_text}"

                # Create prediction config
                prediction_config = {
                    'suggested_models': ['sarima', 'prophet'],
                    'default_periods': 30,
                    'frequency': 'daily'
                }

                # Store preprocessed question (check if exists first)
                cur.execute("""
                    SELECT id FROM prediction.preprocessed_questions
                    WHERE source_question_id = %s AND source_type = %s
                """, (q_id, 'ask'))

                existing = cur.fetchone()

                if existing:
                    # Update existing
                    cur.execute("""
                        UPDATE prediction.preprocessed_questions
                        SET confidence_score = %s,
                            suggested_prediction_question = %s,
                            updated_at = NOW()
                        WHERE id = %s
                        RETURNING id
                    """, (temporal_score, pred_question, existing[0]))
                else:
                    # Insert new
                    cur.execute("""
                        INSERT INTO prediction.preprocessed_questions (
                            source_question_id, source_type, project_id, original_question,
                            original_sql, suggested_prediction_question, data_analysis,
                            prediction_config, confidence_score, status, processed_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                        RETURNING id
                    """, (
                        q_id, 'ask', proj_id, question_text, sql_text,
                        pred_question, json.dumps({}), json.dumps(prediction_config),
                        temporal_score, 'ready' if temporal_score >= 0.7 else 'analyzed'
                    ))

                processed_id = cur.fetchone()[0]
                processed_count += 1

                print(f"  ✅ Processed question {q_id} → prediction {processed_id}")
                print(f"     Confidence: {temporal_score:.2f}")
                print(f"     Prediction: {pred_question[:60]}...")

        conn.commit()
        print(f"\n📈 Analysis complete: {processed_count} questions processed for prediction")

        # Step 4: Show ready questions
        print(f"\n🎯 Step 4: Ready for Prediction")

        cur.execute("""
            SELECT
                id, suggested_prediction_question, confidence_score,
                original_question, status
            FROM prediction.preprocessed_questions
            WHERE status IN ('ready', 'analyzed')
            ORDER BY confidence_score DESC
        """)

        ready_questions = cur.fetchall()
        print(f"Questions ready for prediction: {len(ready_questions)}")

        for rq in ready_questions:
            pid, pred_q, confidence, orig_q, status = rq
            print(f"  📊 ID {pid} | {status.upper()} | Score: {confidence:.2f}")
            print(f"      Original: {orig_q[:50]}...")
            print(f"      Prediction: {pred_q[:50]}...")
            print()

        # Step 5: Demonstrate prediction workflow
        if ready_questions:
            print(f"🚀 Step 5: Prediction Workflow Demo")

            best_question = ready_questions[0]  # Highest confidence
            session_id = f"demo_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            # Create prediction request
            cur.execute("""
                INSERT INTO prediction.prediction_requests (
                    question_id, session_id, prediction_config,
                    custom_parameters, status, started_at
                ) VALUES (%s, %s, %s, %s, 'pending', NOW())
                RETURNING id
            """, (
                best_question[0],
                session_id,
                json.dumps({'models': ['sarima', 'prophet'], 'periods': 30}),
                json.dumps({})
            ))

            request_id = cur.fetchone()[0]
            print(f"✅ Created prediction request {request_id}")
            print(f"   Session: {session_id}")
            print(f"   Question: {best_question[1][:50]}...")

            # Simulate prediction execution
            cur.execute("""
                UPDATE prediction.prediction_requests
                SET status = 'running', progress_percentage = 50, updated_at = NOW()
                WHERE id = %s
            """, (request_id,))

            # Mock results
            mock_results = {
                "predictions": [
                    {
                        "model_name": "sarima",
                        "values": [100 + i * 5 for i in range(30)],
                        "confidence_intervals": {
                            "lower": [95 + i * 4 for i in range(30)],
                            "upper": [105 + i * 6 for i in range(30)]
                        },
                        "metrics": {"mae": 5.2, "rmse": 7.1, "mape": 0.05}
                    }
                ]
            }

            cur.execute("""
                UPDATE prediction.prediction_requests
                SET status = 'completed', progress_percentage = 100,
                    prediction_results = %s, completed_at = NOW(), updated_at = NOW()
                WHERE id = %s
            """, (json.dumps(mock_results), request_id))

            conn.commit()
            print("✅ Completed mock prediction execution")

        # Step 6: System Statistics
        print(f"\n📊 Step 6: System Statistics")

        # Get stats
        cur.execute("SELECT COUNT(*) FROM ui.ask WHERE status = 'completed'")
        total_questions = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM prediction.preprocessed_questions")
        processed_questions = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM prediction.preprocessed_questions WHERE status = 'ready'")
        ready_count = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM prediction.prediction_requests")
        total_predictions = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM prediction.prediction_requests WHERE status = 'completed'")
        completed_predictions = cur.fetchone()[0]

        print(f"  • Total questions in system: {total_questions}")
        print(f"  • Questions processed for prediction: {processed_questions}")
        print(f"  • Questions ready for prediction: {ready_count}")
        print(f"  • Total prediction requests: {total_predictions}")
        print(f"  • Completed predictions: {completed_predictions}")

        print(f"\n🎉 Demo completed successfully!")
        print(f"✅ Core features demonstrated:")
        print(f"   • Question analysis and temporal scoring")
        print(f"   • Prediction opportunity identification")
        print(f"   • Database storage and workflow management")
        print(f"   • Session-based prediction execution")
        print(f"   • Results storage and retrieval")

        print(f"\n🔧 System is ready for:")
        print(f"   • API integration (once Form issues are resolved)")
        print(f"   • Real prediction model integration")
        print(f"   • Frontend visualization of results")
        print(f"   • Scheduled background processing")

    except Exception as e:
        print(f"❌ Error during demonstration: {e}")
        import traceback
        traceback.print_exc()

    finally:
        if 'conn' in locals():
            conn.close()
            print(f"\n🔌 Database connection closed")

if __name__ == "__main__":
    demo_prediction_system()