#!/usr/bin/env python3
"""
Test script to validate WrenAI data endpoint with real questions from the database
"""

import asyncio
import json
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from services.wren_ui_client import wren_ui_client
from services.database import wren_db_manager

async def test_real_questions():
    """Test WrenUIClient with actual questions from the database"""

    print("Testing WrenAI data endpoint with real questions from database...")

    try:
        # Test 1: Get some real questions from the database
        print("\n=== Fetching Real Questions from Database ===")

        query = """
        SELECT id, question, sql, status
        FROM question
        WHERE sql IS NOT NULL
        AND LENGTH(TRIM(sql)) > 0
        ORDER BY id DESC
        LIMIT 5
        """

        questions_df = await wren_db_manager.fetch_data(query)

        if questions_df.empty:
            print("❌ No questions found in database")
            return

        print(f"✅ Found {len(questions_df)} questions with SQL")

        # Test 2: Test WrenUIClient connection first
        print("\n=== Testing WrenUIClient Connection ===")
        connected = await wren_ui_client.test_connection()
        if not connected:
            print("❌ WrenUIClient connection failed")
            return
        print("✅ WrenUIClient connection successful")

        # Test 3: Test each question's SQL
        print("\n=== Testing Real Question SQL Execution ===")

        for _, row in questions_df.iterrows():
            question_id = row['id']
            sql = row['sql']
            question_text = row['question'][:100] + "..." if len(row['question']) > 100 else row['question']

            print(f"\nQuestion {question_id}: {question_text}")
            print(f"SQL: {sql[:100]}...")

            # Test with get_question_data
            success, data = await wren_ui_client.get_question_data(question_id, sql)

            if success:
                print(f"  ✅ SUCCESS: {data['row_count']} rows retrieved")
                print(f"  Columns: {data['columns'][:5]}{'...' if len(data['columns']) > 5 else ''}")
                print(f"  Source: {data['source']}")
                print(f"  Cache hit: {data.get('cache_hit', 'N/A')}")

                # Test DataFrame conversion for larger datasets
                if data['row_count'] > 0:
                    df_success, df = await wren_ui_client.get_dataframe_from_sql(sql, limit=100)
                    if df_success:
                        print(f"  ✅ DataFrame: {len(df)} rows, data types: {dict(df.dtypes)}")
                    else:
                        print(f"  ❌ DataFrame conversion failed")
            else:
                print(f"  ❌ FAILED: {data}")

        print("\n🎉 Real questions test completed!")

    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_real_questions())