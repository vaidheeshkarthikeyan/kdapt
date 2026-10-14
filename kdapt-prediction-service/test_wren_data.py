#!/usr/bin/env python3
"""
Test script to validate WrenDataService with the exact SQL that works in Wren-UI
"""

import asyncio
import json
from src.services.wren_data_service import wren_data_service

async def test_wren_data():
    """Test WrenDataService with exact working SQL from Wren-UI logs"""

    print("Testing WrenDataService with exact Wren-UI SQL pattern...")

    # This is the exact SQL that successfully executes in Wren-UI logs
    test_sql = '''SELECT "occupancy_date", "avg_room_rate", "total_revenue", CASE WHEN EXTRACT(DOW FROM CAST("occupancy_date" AS TIMESTAMP)) IN (0, 6) THEN 'Weekend' ELSE 'Weekday' END AS "weekend_pattern", EXTRACT(MONTH FROM CAST("occupancy_date" AS TIMESTAMP)) AS "month_of_year" FROM "public_hotel_occupancy" WHERE "occupancy_date" >= CURRENT_DATE - INTERVAL '3' YEARS ORDER BY "occupancy_date"'''

    print(f"Test SQL: {test_sql[:100]}...")

    try:
        # Test Ibis execution first
        print("\n=== Testing Ibis Server ===")
        success, data = await wren_data_service.execute_sql_via_ibis(test_sql, limit=10)

        if success:
            print(f"✅ Ibis SUCCESS: {len(data.get('data', []))} rows returned")
            print(f"Columns: {data.get('columns', [])}")
            if data.get('data'):
                print(f"Sample row: {data['data'][0]}")
        else:
            print(f"❌ Ibis FAILED: {data}")

        # Test Engine execution as fallback
        print("\n=== Testing Wren Engine ===")
        success2, data2 = await wren_data_service.execute_sql_via_engine(test_sql, limit=10)

        if success2:
            print(f"✅ Engine SUCCESS: {len(data2.get('data', []))} rows returned")
            print(f"Columns: {data2.get('columns', [])}")
            if data2.get('data'):
                print(f"Sample row: {data2['data'][0]}")
        else:
            print(f"❌ Engine FAILED: {data2}")

        # Test hotel occupancy function
        print("\n=== Testing Hotel Occupancy Function ===")
        success3, df = await wren_data_service.get_hotel_occupancy_for_prediction()

        if success3:
            print(f"✅ Hotel Occupancy SUCCESS: {len(df)} rows in DataFrame")
            print(f"Columns: {list(df.columns)}")
            print(f"Data types: {df.dtypes.to_dict()}")
            if not df.empty:
                print(f"Sample row: {df.iloc[0].to_dict()}")
        else:
            print(f"❌ Hotel Occupancy FAILED")

    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_wren_data())