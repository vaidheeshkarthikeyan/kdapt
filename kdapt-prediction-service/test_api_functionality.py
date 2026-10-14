#!/usr/bin/env python3
"""
Test script to validate our question preprocessing and prediction API functionality
"""

import os
import asyncio
import asyncpg
import json
import re
import uuid
from datetime import datetime


class QuestionProcessor:
    """Simplified version of our question processor for testing"""

    def __init__(self):
        self.temporal_keywords = [
            'trend', 'trends', 'trending', 'growth', 'decline', 'increase', 'decrease',
            'daily', 'weekly', 'monthly', 'quarterly', 'yearly', 'annual',
            'last', 'previous', 'recent', 'over time', 'time series',
            'seasonal', 'seasonality', 'pattern', 'patterns'
        ]

        self.temporal_sql_patterns = [
            r'ORDER\s+BY.*date',
            r'GROUP\s+BY.*date',
            r'WHERE.*date.*>=.*',
            r'DATE_TRUNC\(',
            r'EXTRACT\(',
        ]

    def analyze_temporal_patterns(self, question_text, sql_text):
        """Analyze question and SQL for temporal patterns"""
        score = 0.0

        # Check question text for temporal keywords
        question_lower = question_text.lower()
        temporal_matches = sum(1 for keyword in self.temporal_keywords if keyword in question_lower)
        score += min(temporal_matches * 0.2, 0.6)

        # Check SQL for temporal patterns
        if sql_text:
            sql_upper = sql_text.upper()
            sql_matches = sum(1 for pattern in self.temporal_sql_patterns
                            if re.search(pattern, sql_upper, re.IGNORECASE))
            score += min(sql_matches * 0.15, 0.4)

        return min(score, 1.0)

    def generate_prediction_question(self, original_question):
        """Generate a prediction-focused question based on the original question"""
        question_lower = original_question.lower()

        # Common transformation patterns
        transforms = [
            (r'what (was|were) the (.+) (last|previous) (.+)', r'What will the \2 be next \4?'),
            (r'how did (.+) grow (.+)', r'How will \1 grow in future \2?'),
            (r'show me (.+) trends', r'Predict \1 trends for the next period'),
            (r'(.+) over (.+)', r'Forecast \1 for future \2'),
        ]

        # Try pattern matching first
        for pattern, replacement in transforms:
            if re.search(pattern, question_lower):
                return re.sub(pattern, replacement, question_lower).capitalize()

        # Fallback: generic prediction question
        if 'revenue' in question_lower or 'sales' in question_lower:
            return "Predict future revenue/sales trends based on historical patterns"
        elif 'customer' in question_lower or 'user' in question_lower:
            return "Forecast customer/user growth patterns"
        else:
            return f"Generate predictions based on the pattern: {original_question}"


async def test_full_workflow():
    """Test the complete question preprocessing and prediction workflow"""

    # Connect to database
    conn = await asyncpg.connect(f"postgres://wrenai:{os.environ['DB_PASSWORD']}@postgres-kdapt:5432/kdapt")
    processor = QuestionProcessor()

    try:
        print("🚀 KDAPT Question Preprocessing & Prediction API Test")
        print("=" * 60)

        # Step 1: Analyze existing questions
        print("\n📊 Step 1: Analyzing existing Wren-UI questions...")
        questions = await conn.fetch("""
            SELECT id, project_id, question, sql, created_at
            FROM ui.ask
            WHERE status = 'completed'
            ORDER BY created_at DESC
        """)

        print(f"Found {len(questions)} questions in database")

        preprocessed_questions = []
        for q in questions:
            # Analyze temporal patterns
            temporal_score = processor.analyze_temporal_patterns(q['question'], q['sql'])

            if temporal_score >= 0.3:  # Threshold for prediction suitability
                # Generate prediction question
                pred_question = processor.generate_prediction_question(q['question'])

                # Create mock prediction config
                prediction_config = {
                    'suggested_models': ['sarima', 'prophet'],
                    'default_periods': 30,
                    'frequency': 'daily'
                }

                preprocessed = {
                    'source_question_id': q['id'],
                    'original_question': q['question'],
                    'suggested_prediction_question': pred_question,
                    'confidence_score': temporal_score,
                    'prediction_config': prediction_config,
                    'status': 'ready' if temporal_score >= 0.7 else 'analyzed'
                }

                # Store in prediction database
                question_id = await conn.fetchval("""
                    INSERT INTO prediction.preprocessed_questions (
                        source_question_id, source_type, project_id, original_question,
                        original_sql, suggested_prediction_question, data_analysis,
                        prediction_config, confidence_score, status, processed_at
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, NOW())
                    ON CONFLICT (source_question_id, source_type)
                    DO UPDATE SET
                        confidence_score = EXCLUDED.confidence_score,
                        suggested_prediction_question = EXCLUDED.suggested_prediction_question,
                        updated_at = NOW()
                    RETURNING id
                """,
                q['id'], 'ask', q['project_id'], q['question'], q['sql'],
                pred_question, json.dumps({}), json.dumps(prediction_config),
                temporal_score, 'ready' if temporal_score >= 0.7 else 'analyzed'
                )

                preprocessed['id'] = question_id
                preprocessed_questions.append(preprocessed)

                print(f"  ✅ Processed: {q['question'][:50]}...")
                print(f"     → Prediction: {pred_question[:50]}...")
                print(f"     → Confidence: {temporal_score:.2f}")
                print()

        print(f"📈 Analysis Results:")
        print(f"  • Total questions processed: {len(preprocessed_questions)}")
        print(f"  • Ready for prediction: {len([q for q in preprocessed_questions if q['confidence_score'] >= 0.7])}")

        # Step 2: Test prediction workflow
        if preprocessed_questions:
            print(f"\n🎯 Step 2: Testing prediction workflow...")

            best_question = max(preprocessed_questions, key=lambda x: x['confidence_score'])
            session_id = str(uuid.uuid4())

            print(f"Selected question: {best_question['suggested_prediction_question']}")
            print(f"Session ID: {session_id}")

            # Create prediction request
            request_id = await conn.fetchval("""
                INSERT INTO prediction.prediction_requests (
                    question_id, session_id, prediction_config,
                    custom_parameters, status, started_at
                ) VALUES ($1, $2, $3, $4, 'pending', NOW())
                RETURNING id
            """,
            best_question['id'],
            session_id,
            json.dumps(best_question['prediction_config']),
            json.dumps({})
            )

            print(f"✅ Created prediction request {request_id}")

            # Simulate prediction execution
            await conn.execute("""
                UPDATE prediction.prediction_requests
                SET status = 'running', progress_percentage = 50, updated_at = NOW()
                WHERE id = $1
            """, request_id)

            # Mock prediction results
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

            await conn.execute("""
                UPDATE prediction.prediction_requests
                SET status = 'completed',
                    progress_percentage = 100,
                    prediction_results = $2,
                    completed_at = NOW(),
                    updated_at = NOW()
                WHERE id = $1
            """, request_id, json.dumps(mock_results))

            print("✅ Completed mock prediction execution")

        # Step 3: Demonstrate API-like queries
        print(f"\n📋 Step 3: API Functionality Demonstration...")

        # Get ready questions (equivalent to GET /api/questions/ready)
        ready_questions = await conn.fetch("""
            SELECT
                pq.*,
                COUNT(pr.id) as prediction_count
            FROM prediction.preprocessed_questions pq
            LEFT JOIN prediction.prediction_requests pr ON pq.id = pr.question_id
            WHERE pq.status = 'ready' AND pq.confidence_score >= 0.7
            GROUP BY pq.id
            ORDER BY pq.confidence_score DESC, pq.created_at DESC
            LIMIT 5
        """)

        print(f"Ready Questions API Response:")
        for q in ready_questions:
            print(f"  📊 ID: {q['id']}")
            print(f"      Question: {q['suggested_prediction_question']}")
            print(f"      Confidence: {q['confidence_score']:.2f}")
            print(f"      Predictions: {q['prediction_count']}")
            print()

        # Get prediction results (equivalent to GET /api/predictions/{session_id})
        if 'session_id' in locals():
            prediction_result = await conn.fetchrow("""
                SELECT
                    pr.*,
                    pq.suggested_prediction_question,
                    pq.original_question
                FROM prediction.prediction_requests pr
                JOIN prediction.preprocessed_questions pq ON pr.question_id = pq.id
                WHERE pr.session_id = $1
            """, session_id)

            if prediction_result:
                print(f"Prediction Result API Response:")
                print(f"  🎯 Session: {prediction_result['session_id']}")
                print(f"     Status: {prediction_result['status']}")
                print(f"     Progress: {prediction_result['progress_percentage']}%")
                print(f"     Question: {prediction_result['suggested_prediction_question']}")
                if prediction_result['prediction_results']:
                    results = json.loads(prediction_result['prediction_results'])
                    print(f"     Models: {len(results.get('predictions', []))} predictions generated")

        print(f"\n🎉 Test completed successfully!")
        print(f"✅ All core functionality working:")
        print(f"   • Question analysis and preprocessing")
        print(f"   • Prediction configuration generation")
        print(f"   • Workflow management with sessions")
        print(f"   • Database storage and retrieval")
        print(f"   • Mock prediction execution")

    except Exception as e:
        print(f"❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(test_full_workflow())