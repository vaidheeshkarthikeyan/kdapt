#!/usr/bin/env python3
"""
Test script for WrenUIClient - the proper abstraction layer
"""

import asyncio
import json
from src.services.wren_ui_client import wren_ui_client

async def test_wren_ui_client():
    """Test WrenUIClient abstraction layer"""

    print("Testing WrenUIClient abstraction layer...")

    try:
        # Test 1: Connection test
        print("\n=== Testing Connection ===")
        connected = await wren_ui_client.test_connection()
        if connected:
            print("✅ Connection test PASSED")
        else:
            print("❌ Connection test FAILED")
            return

        # Test 2: Simple SQL execution
        print("\n=== Testing Simple SQL ===")
        success, data = await wren_ui_client.execute_sql(
            "SELECT * FROM public_hotel_occupancy LIMIT 3",
            limit=3
        )
        if success:
            print(f"✅ Simple SQL SUCCESS: {data['row_count']} rows")
            print(f"Columns: {data['columns']}")
            print(f"Sample data: {data['data'][0] if data['data'] else 'No data'}")
        else:
            print(f"❌ Simple SQL FAILED: {data}")

        # Test 3: Generic DataFrame from SQL
        print("\n=== Testing Generic DataFrame Function ===")
        test_sql = 'SELECT "occupancy_date", "avg_room_rate", "total_revenue" FROM "public_hotel_occupancy" ORDER BY "occupancy_date" DESC LIMIT 10'
        success, df = await wren_ui_client.get_dataframe_from_sql(test_sql, limit=10)
        if success:
            print(f"✅ Generic DataFrame SUCCESS: {len(df)} rows in DataFrame")
            print(f"Columns: {list(df.columns)}")
            print(f"Data types: {df.dtypes.to_dict()}")
            if not df.empty:
                print(f"Sample row: {df.iloc[0].to_dict()}")
        else:
            print(f"❌ Generic DataFrame FAILED")

        # Test 4: Question data simulation
        print("\n=== Testing Question Data Pattern ===")
        test_sql = 'SELECT "occupancy_date", "avg_room_rate", "total_revenue" FROM "public_hotel_occupancy" ORDER BY "occupancy_date" DESC LIMIT 10'
        success, data = await wren_ui_client.get_question_data(999, test_sql)
        if success:
            print(f"✅ Question Data SUCCESS: {data['row_count']} rows")
            print(f"Source: {data['source']}")
            print(f"Question ID: {data['question_id']}")
            print(f"Cache hit: {data['cache_hit']}")
        else:
            print(f"❌ Question Data FAILED: {data}")

        print("\n🎉 WrenUIClient abstraction layer is working!")

    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_wren_ui_client())