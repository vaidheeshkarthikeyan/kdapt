"""
Static reference data for the Hospitality demo.

Company: Cascade Hotels & Resorts, four US properties. Rooms run on an Oracle
Opera-style PMS, food & beverage on a Simphony-style POS, purchasing and
payables on SAP Business One. Every company, account, vendor and menu name is
fictional. All money USD.
"""

from __future__ import annotations

# property code, name, city, state, type, rooms, base occupancy midweek/weekend,
# base ADR, seasonality profile, avg length of stay
PROPERTIES = [
    ("SEA", "Cascade Seattle Downtown", "Seattle", "WA", "Business", 340, (0.88, 0.70), 239, "summer", 1.8),
    ("SCT", "Cascade Scottsdale Resort & Spa", "Scottsdale", "AZ", "Resort", 280, (0.66, 0.82), 289, "winter_sun", 3.6),
    ("DEN", "Cascade Denver Airport", "Denver", "CO", "Airport", 260, (0.82, 0.74), 169, "flat", 1.3),
    ("PDX", "Cascade Portland Pearl", "Portland", "OR", "Boutique", 170, (0.74, 0.88), 219, "summer", 2.0),
]

# room type code, name, share of rooms, ADR factor
ROOM_TYPES = [
    ("KNG", "Standard King", 0.40, 1.00),
    ("QQ", "Standard Two Queens", 0.35, 1.05),
    ("DLX", "Deluxe King View", 0.17, 1.30),
    ("STE", "One-Bedroom Suite", 0.08, 1.85),
]

# segment, share by property type, rate factor, lead days (mean), LOS factor
SEGMENTS = {
    "Corporate":    ({"Business": 0.42, "Resort": 0.08, "Airport": 0.30, "Boutique": 0.20}, 0.92, 9, 0.9),
    "Leisure":      ({"Business": 0.28, "Resort": 0.62, "Airport": 0.25, "Boutique": 0.55}, 1.05, 35, 1.2),
    "Group":        ({"Business": 0.18, "Resort": 0.22, "Airport": 0.10, "Boutique": 0.12}, 0.85, 75, 1.0),
    "Government":   ({"Business": 0.07, "Resort": 0.02, "Airport": 0.10, "Boutique": 0.05}, 0.80, 14, 0.9),
    "Airline Crew": ({"Business": 0.05, "Resort": 0.06, "Airport": 0.25, "Boutique": 0.08}, 0.55, 20, 0.7),
}

# channel code, name, commission %, cancellation rate, no-show rate
CHANNELS = [
    ("WEB", "Brand website", 0.0, 0.12, 0.010),
    ("CALL", "Call center / phone", 0.0, 0.10, 0.010),
    ("OTA-TN", "OTA - TripNest", 18.0, 0.28, 0.040),
    ("OTA-SF", "OTA - StayFinder", 16.0, 0.26, 0.035),
    ("GDS", "GDS / travel agent", 10.0, 0.09, 0.012),
    ("GRP", "Group sales", 0.0, 0.05, 0.005),
    ("WALK", "Walk-in", 0.0, 0.0, 0.0),
]

# rate plan code, name, discount vs BAR, refundable
RATE_PLANS = [
    ("BAR", "Best Available Rate", 0.00, True),
    ("ADVP", "Advance Purchase (non-refundable)", 0.18, False),
    ("CORP", "Corporate Negotiated", 0.15, True),
    ("GRP", "Group Block", 0.20, True),
    ("GOV", "Government Per Diem", 0.25, True),
    ("CREW", "Airline Crew Contract", 0.45, True),
    ("PKG", "Bed & Breakfast Package", -0.12, True),
]

# company accounts: name, property, share of corporate segment, storyline status
COMPANY_ACCOUNTS = [
    ("Northwind Software Inc.", "SEA", 0.38, "lost"),      # moved its business ~6 months ago
    ("Pacific Biotech Partners", "SEA", 0.15, None),
    ("Emerald City Consulting", "SEA", 0.10, None),
    ("Summit Aerospace", "DEN", 0.22, None),
    ("Front Range Energy", "DEN", 0.14, None),
    ("Willamette Design Group", "PDX", 0.25, None),
    ("Rose City Health", "PDX", 0.15, None),
    ("Desert Ridge Medical", "SCT", 0.30, None),
    ("Sonoran Financial", "SCT", 0.20, None),
    ("Blue Sky Airlines", "DEN", 0.0, "crew"),
    ("Coastal Airways", "SEA", 0.0, "crew"),
]

# city-wide event at DEN: name, start offset days (relative to as-of), length
CONFERENCE = ("Rocky Mountain HealthTech Summit", -24, 4)

# Simphony revenue centers: number, name, property, type, seats, daily checks, food share
REVENUE_CENTERS = [
    (101, "Pike & Pine Steakhouse", "SEA", "Restaurant", 140, 115, 0.72),
    (102, "Lobby Bar Seattle", "SEA", "Bar", 70, 95, 0.25),
    (201, "Saguaro Grill", "SCT", "Restaurant", 180, 120, 0.68),
    (202, "Oasis Pool Bar", "SCT", "Bar", 90, 85, 0.30),
    (203, "In-Room Dining Scottsdale", "SCT", "In-Room Dining", 0, 48, 0.75),
    (301, "Runway Cafe", "DEN", "Cafe", 110, 170, 0.80),
    (302, "Altitude Bar", "DEN", "Bar", 60, 70, 0.22),
    (401, "Pearl Bistro", "PDX", "Restaurant", 90, 85, 0.70),
]
STEAKHOUSE_RVC = 101
IRD_RVC = 203

MEAL_PERIODS = [(1, "Breakfast"), (2, "Lunch"), (3, "Dinner"), (4, "Late Night")]

# Menu: (group, family, item name, price, food cost ratio, main ingredient, popularity)
MENU = {
    "Restaurant": [
        ("Food", "Appetizers", "Shrimp Cocktail", 19, 0.33, "SHRIMP", 1.0),
        ("Food", "Appetizers", "Burrata & Heirloom Tomato", 17, 0.27, "BURRATA", 0.9),
        ("Food", "Appetizers", "Crispy Calamari", 16, 0.24, "SQUID", 1.1),
        ("Food", "Appetizers", "Wedge Salad", 14, 0.22, "LETTUCE", 0.9),
        ("Food", "Entrees", "Pan-Roasted Salmon", 36, 0.31, "SALMON", 1.2),
        ("Food", "Entrees", "Herb Roasted Chicken", 29, 0.25, "CHICKEN", 1.0),
        ("Food", "Entrees", "Wild Mushroom Risotto", 26, 0.20, "MUSHROOM", 0.6),
        ("Food", "Entrees", "Seared Halibut", 42, 0.34, "HALIBUT", 0.7),
        ("Food", "Steaks", "Ribeye 16 oz", 58, 0.27, "BEEF-RIB", 1.3),
        ("Food", "Steaks", "New York Strip 14 oz", 52, 0.27, "BEEF-STRIP", 1.1),
        ("Food", "Steaks", "Filet Mignon 8 oz", 59, 0.29, "BEEF-FILET", 1.0),
        ("Food", "Steaks", "Braised Short Rib", 41, 0.26, "BEEF-SHORT", 0.8),
        ("Food", "Steaks", "Wagyu Burger", 26, 0.29, "BEEF-GROUND", 1.2),
        ("Food", "Desserts", "Chocolate Lava Cake", 13, 0.20, "CHOCOLATE", 0.9),
        ("Food", "Desserts", "Seasonal Fruit Tart", 12, 0.22, "BERRIES", 0.5),
        ("Beverage", "Wine", "Glass of Cabernet", 16, 0.24, "WINE-RED", 1.3),
        ("Beverage", "Wine", "Glass of Chardonnay", 15, 0.24, "WINE-WHITE", 1.0),
        ("Beverage", "Cocktails", "Old Fashioned", 17, 0.19, "BOURBON", 1.0),
        ("Beverage", "Beer", "Local IPA Draft", 9, 0.22, "BEER-KEG", 0.9),
        ("Beverage", "Non-Alcoholic", "Sparkling Water", 6, 0.15, "WATER", 0.8),
    ],
    "Bar": [
        ("Food", "Bar Bites", "Truffle Fries", 12, 0.18, "POTATO", 1.4),
        ("Food", "Bar Bites", "Chicken Wings", 16, 0.30, "CHICKEN", 1.2),
        ("Food", "Bar Bites", "Sliders Trio", 18, 0.31, "BEEF-GROUND", 1.0),
        ("Food", "Bar Bites", "Fish Tacos", 17, 0.29, "COD", 0.9),
        ("Beverage", "Cocktails", "House Margarita", 15, 0.18, "TEQUILA", 1.4),
        ("Beverage", "Cocktails", "Espresso Martini", 17, 0.20, "VODKA", 1.1),
        ("Beverage", "Cocktails", "Old Fashioned", 17, 0.19, "BOURBON", 1.0),
        ("Beverage", "Beer", "Local IPA Draft", 9, 0.22, "BEER-KEG", 1.5),
        ("Beverage", "Beer", "Mexican Lager Bottle", 8, 0.25, "BEER-BTL", 1.1),
        ("Beverage", "Wine", "Glass of Rose", 14, 0.24, "WINE-ROSE", 0.9),
        ("Beverage", "Non-Alcoholic", "Craft Soda", 6, 0.16, "SODA", 0.7),
    ],
    "In-Room Dining": [
        ("Food", "Breakfast", "American Breakfast", 32, 0.24, "EGGS", 1.3),
        ("Food", "Breakfast", "Avocado Toast", 21, 0.23, "AVOCADO", 1.0),
        ("Food", "Entrees", "Club Sandwich", 24, 0.26, "TURKEY", 1.1),
        ("Food", "Entrees", "Cheeseburger", 26, 0.29, "BEEF-GROUND", 1.2),
        ("Food", "Entrees", "Caesar Salad with Chicken", 23, 0.25, "CHICKEN", 0.9),
        ("Food", "Entrees", "Margherita Flatbread", 22, 0.20, "FLOUR", 0.8),
        ("Food", "Desserts", "Cheesecake", 12, 0.21, "CREAM-CHEESE", 0.6),
        ("Beverage", "Non-Alcoholic", "Fresh Orange Juice", 9, 0.25, "ORANGES", 1.0),
        ("Beverage", "Wine", "Bottle of Pinot Noir", 68, 0.30, "WINE-RED", 0.4),
    ],
    "Cafe": [
        ("Food", "Breakfast", "Breakfast Burrito", 15, 0.24, "EGGS", 1.4),
        ("Food", "Breakfast", "Yogurt Parfait", 10, 0.22, "YOGURT", 1.0),
        ("Food", "Breakfast", "Blueberry Muffin", 5, 0.20, "FLOUR", 1.2),
        ("Food", "Lunch", "Turkey Pesto Panini", 16, 0.27, "TURKEY", 1.1),
        ("Food", "Lunch", "Grain Bowl", 15, 0.24, "QUINOA", 0.8),
        ("Food", "Lunch", "Cheeseburger", 18, 0.30, "BEEF-GROUND", 1.0),
        ("Beverage", "Coffee", "Drip Coffee", 4, 0.12, "COFFEE", 1.8),
        ("Beverage", "Coffee", "Latte", 6, 0.16, "MILK", 1.5),
        ("Beverage", "Non-Alcoholic", "Bottled Juice", 5, 0.35, "JUICE", 0.8),
    ],
}

# Ingredients (SAP B1 OITM): code -> (name, unit, base price per unit, vendor, price shape)
INGREDIENTS = {
    "BEEF-RIB": ("Beef ribeye, prime (lb)", "lb", 17.50, "V-PPM", "beef"),
    "BEEF-STRIP": ("Beef NY strip, prime (lb)", "lb", 15.80, "V-PPM", "beef"),
    "BEEF-FILET": ("Beef tenderloin (lb)", "lb", 24.00, "V-PPM", "beef"),
    "BEEF-SHORT": ("Beef short rib (lb)", "lb", 9.40, "V-PPM", "beef"),
    "BEEF-GROUND": ("Ground beef 80/20 (lb)", "lb", 5.60, "V-PPM", "beef"),
    "CHICKEN": ("Chicken, air-chilled (lb)", "lb", 3.90, "V-PPM", "mild"),
    "TURKEY": ("Roast turkey breast (lb)", "lb", 7.20, "V-PPM", "mild"),
    "SALMON": ("King salmon fillet (lb)", "lb", 16.50, "V-NWS", "mild"),
    "HALIBUT": ("Pacific halibut (lb)", "lb", 21.00, "V-NWS", "mild"),
    "SHRIMP": ("Shrimp 16/20 (lb)", "lb", 12.80, "V-NWS", "flat"),
    "SQUID": ("Calamari (lb)", "lb", 6.90, "V-NWS", "flat"),
    "COD": ("Cod fillet (lb)", "lb", 9.80, "V-NWS", "flat"),
    "LETTUCE": ("Iceberg & romaine (case)", "case", 38.0, "V-EVP", "flat"),
    "MUSHROOM": ("Wild mushrooms (lb)", "lb", 11.0, "V-EVP", "flat"),
    "BERRIES": ("Mixed berries (flat)", "flat", 32.0, "V-EVP", "flat"),
    "AVOCADO": ("Avocados (case)", "case", 54.0, "V-EVP", "mild"),
    "ORANGES": ("Juice oranges (case)", "case", 41.0, "V-EVP", "flat"),
    "POTATO": ("Russet potatoes (50 lb)", "bag", 29.0, "V-EVP", "flat"),
    "QUINOA": ("Quinoa (25 lb)", "bag", 62.0, "V-EVP", "flat"),
    "BURRATA": ("Burrata (lb)", "lb", 13.5, "V-MTD", "flat"),
    "EGGS": ("Cage-free eggs (case 15 dz)", "case", 52.0, "V-MTD", "mild"),
    "MILK": ("Whole milk (gal)", "gal", 4.6, "V-MTD", "flat"),
    "YOGURT": ("Greek yogurt (5 lb)", "tub", 18.0, "V-MTD", "flat"),
    "CREAM-CHEESE": ("Cream cheese (3 lb)", "tub", 12.0, "V-MTD", "flat"),
    "FLOUR": ("Bakery dough & flour (case)", "case", 36.0, "V-SBK", "flat"),
    "CHOCOLATE": ("Dark chocolate (lb)", "lb", 9.5, "V-SBK", "flat"),
    "COFFEE": ("Espresso beans (lb)", "lb", 11.5, "V-CBD", "flat"),
    "WINE-RED": ("Cabernet / Pinot (bottle)", "btl", 14.0, "V-CBD", "flat"),
    "WINE-WHITE": ("Chardonnay (bottle)", "btl", 12.0, "V-CBD", "flat"),
    "WINE-ROSE": ("Rose (bottle)", "btl", 11.0, "V-CBD", "flat"),
    "BOURBON": ("Bourbon (liter)", "ltr", 32.0, "V-CBD", "flat"),
    "TEQUILA": ("Tequila blanco (liter)", "ltr", 29.0, "V-CBD", "flat"),
    "VODKA": ("Vodka (liter)", "ltr", 22.0, "V-CBD", "flat"),
    "BEER-KEG": ("Local IPA (1/2 bbl keg)", "keg", 185.0, "V-CBD", "flat"),
    "BEER-BTL": ("Mexican lager (case 24)", "case", 34.0, "V-CBD", "flat"),
    "SODA": ("Craft soda (case 24)", "case", 26.0, "V-CBD", "flat"),
    "WATER": ("Sparkling water (case 24)", "case", 22.0, "V-CBD", "flat"),
    "JUICE": ("Bottled juice (case 24)", "case", 30.0, "V-CBD", "flat"),
}

VENDORS = [
    ("V-PPM", "Pacific Prime Meats", "Kent, WA"),
    ("V-NWS", "Northwest Seafood Co.", "Seattle, WA"),
    ("V-EVP", "Evergreen Produce", "Tacoma, WA"),
    ("V-MTD", "Mountain Dairy Cooperative", "Greeley, CO"),
    ("V-SBK", "Sunrise Bakery Supply", "Phoenix, AZ"),
    ("V-CBD", "Cascade Beverage Distributors", "Portland, OR"),
]
BEEF_RISE = 0.30     # beef prices up ~30% over the last 4 months
