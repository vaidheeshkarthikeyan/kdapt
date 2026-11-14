"""
Static reference data for the Retail demo (SAP Business One-style).

Company: Northloom Apparel, a US fashion retailer with 16 stores in five
states plus a webstore, supplied from one distribution center. Every company,
vendor, person and product name is fictional. All money USD.
"""

from __future__ import annotations

COMPANY = "Northloom Apparel"

# Warehouses (OWHS): code, name, city, state, region, type, relative traffic, sq ft, opened
STORES = [
    ("ATX01", "Austin - South Congress", "Austin", "TX", "South", "Store", 1.15, 6200, "2017-04-01"),
    ("DAL01", "Dallas - Knox Street", "Dallas", "TX", "South", "Store", 1.10, 6800, "2016-09-01"),
    ("HOU01", "Houston - Rice Village", "Houston", "TX", "South", "Store", 1.00, 6000, "2018-03-01"),
    ("SAT01", "San Antonio - The Pearl", "San Antonio", "TX", "South", "Store", 0.80, 5200, "2020-10-01"),
    ("PHX01", "Phoenix - Biltmore", "Phoenix", "AZ", "Southwest", "Store", 0.95, 5800, "2017-11-01"),
    ("SCT01", "Scottsdale - Old Town", "Scottsdale", "AZ", "Southwest", "Store", 1.05, 5600, "2019-02-01"),
    ("TUC01", "Tucson - La Encantada", "Tucson", "AZ", "Southwest", "Store", 0.70, 4800, "2021-05-01"),
    ("DEN01", "Denver - Cherry Creek", "Denver", "CO", "Mountain", "Store", 1.20, 7000, "2015-06-01"),
    ("BOU01", "Boulder - Pearl Street", "Boulder", "CO", "Mountain", "Store", 0.90, 5000, "2018-08-01"),
    ("COS01", "Colorado Springs - Downtown", "Colorado Springs", "CO", "Mountain", "Store", 0.75, 4900, "2022-04-01"),
    ("CHI01", "Chicago - Michigan Avenue", "Chicago", "IL", "Midwest", "Store", 1.35, 8200, "2015-10-01"),
    ("CHI02", "Chicago - Wicker Park", "Chicago", "IL", "Midwest", "Store", 0.95, 5400, "2019-09-01"),
    ("NAP01", "Naperville - Downtown", "Naperville", "IL", "Midwest", "Store", 0.80, 5100, "2021-03-01"),
    ("MSP01", "Minneapolis - Uptown", "Minneapolis", "MN", "Midwest", "Store", 1.00, 6100, "2016-05-01"),
    ("STP01", "St. Paul - Grand Avenue", "St. Paul", "MN", "Midwest", "Store", 0.75, 4700, "2020-06-01"),
    ("EDN01", "Edina - 50th & France", "Edina", "MN", "Midwest", "Store", 0.85, 5000, "2022-09-01"),
]
WEBSTORE = ("WEB01", "Webstore fulfillment", "Edison", "NJ", "Online", "Online", 3.2, 0, "2015-01-01")
DC = ("DC01", "Distribution Center", "Columbus", "OH", "DC", "DC", 0.0, 220000, "2015-01-01")
COLD_REGIONS = {"Mountain", "Midwest"}       # cold snap boosts knitwear/outerwear here
COMPETITOR_STORE = "ATX01"                   # rival opened nearby ~5 months ago

# Item groups (OITB): code, name, size run, list price range, cost ratio, styles by season
#   seasons: SS (spring/summer), FW (fall/winter), HO (holiday), CORE (all year)
GROUPS = [
    (101, "Outerwear", "alpha", (89, 249), 0.42, {"SS": 6, "FW": 14, "HO": 4, "CORE": 2}),
    (102, "Knitwear", "alpha", (49, 149), 0.40, {"SS": 4, "FW": 18, "HO": 8, "CORE": 4}),
    (103, "Tops", "alpha", (24, 69), 0.36, {"SS": 18, "FW": 14, "HO": 6, "CORE": 12}),
    (104, "Dresses", "alpha", (59, 179), 0.38, {"SS": 18, "FW": 8, "HO": 6, "CORE": 3}),
    (105, "Denim", "waist", (69, 139), 0.40, {"SS": 4, "FW": 8, "HO": 0, "CORE": 10}),
    (106, "Pants", "alpha", (54, 119), 0.39, {"SS": 8, "FW": 10, "HO": 2, "CORE": 8}),
    (107, "Activewear", "alpha", (34, 98), 0.37, {"SS": 10, "FW": 8, "HO": 4, "CORE": 10}),
    (108, "Accessories", "one", (19, 89), 0.34, {"SS": 10, "FW": 10, "HO": 12, "CORE": 8}),
]

SIZE_RUNS = {
    "alpha": (["XS", "S", "M", "L", "XL"], [0.10, 0.24, 0.32, 0.22, 0.12]),
    "waist": (["28", "30", "32", "34", "36", "38", "40"], [0.05, 0.17, 0.28, 0.26, 0.14, 0.06, 0.04]),
    "one": (["OS"], [1.0]),
}

STYLE_WORDS = {
    "Outerwear": (["Harbor", "Summit", "Ridge", "Alder", "Cascade", "Timber", "Prairie", "Hudson", "Larkin", "Bristol"],
                  ["Trench Coat", "Puffer Jacket", "Rain Shell", "Wool Overcoat", "Quilted Vest", "Bomber Jacket",
                   "Utility Jacket", "Parka", "Denim Jacket", "Field Jacket"]),
    "Knitwear": (["Alpine", "Heather", "Fireside", "Nordic", "Willow", "Cobble", "Sable", "Moss", "Loft", "Birch"],
                 ["Cable Crewneck", "Merino V-Neck", "Chunky Cardigan", "Turtleneck", "Fisherman Sweater",
                  "Cashmere Crew", "Half-Zip Pullover", "Ribbed Cardigan", "Mock Neck", "Sweater Vest"]),
    "Tops": (["Everyday", "Coastal", "Easy", "Sunday", "Linen", "Studio", "Weekend", "Breeze", "Classic", "Soft"],
             ["Crew Tee", "Tank", "Oxford Shirt", "Button-Down", "Henley", "Blouse", "Pocket Tee", "Camp Shirt",
              "Long-Sleeve Tee", "Polo"]),
    "Dresses": (["Marlow", "Sienna", "Clover", "Juniper", "Delia", "Rosa", "Hazel", "Ivy", "Nora", "Tessa"],
                ["Wrap Dress", "Slip Dress", "Shirt Dress", "Midi Dress", "Maxi Dress", "Sweater Dress",
                 "Smocked Dress", "Tiered Dress", "Sheath Dress", "Knit Dress"]),
    "Denim": (["Ellis", "Rowan", "Carver", "Logan", "Dakota", "Mercer", "Sloane", "Arlo", "Reed", "Quinn"],
              ["Slim Jean", "Straight Jean", "Bootcut Jean", "Relaxed Jean", "Skinny Jean", "Wide-Leg Jean",
               "High-Rise Jean", "Tapered Jean", "Mom Jean", "Carpenter Jean"]),
    "Pants": (["Metro", "Canyon", "Atlas", "Union", "Sierra", "Grove", "Ashby", "Penn", "Fulton", "Lake"],
              ["Chino", "Trouser", "Cargo Pant", "Jogger", "Linen Pant", "Corduroy Pant", "Pleated Trouser",
               "Ankle Pant", "Wide Trouser", "Utility Pant"]),
    "Activewear": (["Tempo", "Stride", "Flow", "Peak", "Pulse", "Vista", "Core", "Trail", "Motion", "Zen"],
                   ["Legging", "Sports Bra", "Running Short", "Track Jacket", "Training Tee", "Yoga Pant",
                    "Fleece Hoodie", "Bike Short", "Quarter-Zip", "Tank"]),
    "Accessories": (["Northloom", "Market", "Heritage", "Field", "Lumen", "Canvas", "Copper", "Meadow", "Union", "Pine"],
                    ["Beanie", "Scarf", "Tote Bag", "Leather Belt", "Crossbody Bag", "Baseball Cap", "Gloves",
                     "Wool Socks 3-Pack", "Sunglasses", "Bucket Hat"]),
}

COLORS = ["Black", "Navy", "Heather Gray", "Ivory", "Camel", "Olive", "Rust", "Sage", "Chambray", "Burgundy",
          "Charcoal", "Oatmeal", "Dusty Rose", "Indigo", "Forest"]

# Vendors (OCRD CardType S): code, name, country, groups, lead days
VENDORS = [
    ("V-DHK01", "Dhaka Knit Garments Ltd", "Bangladesh", [103, 107], 95),
    ("V-SGN01", "Saigon Apparel Manufacturing", "Vietnam", [103, 104, 106, 107], 90),
    ("V-GZK01", "Guangzhou Knitworks Co.", "China", [102, 108], 100),
    ("V-NBO01", "Ningbo Outerwear Industrial", "China", [101], 110),
    ("V-IST01", "Istanbul Denim Mills", "Turkey", [105, 106], 75),
    ("V-LAC01", "LA Cut & Sew Collective", "USA", [103, 104], 35),
    ("V-TRP01", "Tiruppur Cotton Exports", "India", [103, 107, 108], 90),
    ("V-LEO01", "Leon Leather Goods S.A.", "Mexico", [108], 45),
]

# Promotions (kd_promo, SAP B1 user-defined table @KD_PROMO): code, name, type,
# start offset, length days, discount %, eligible group (None = all), eligible
# flag ("basic" = basic tees/tanks only), demand uplift
# Offsets are relative to as-of (negative = in the past).
PROMOS = [
    ("PR-2501", "Spring Refresh 25% Tops & Dresses", "Percent off", -605, 10, 25, 103, None, 1.5),
    ("PR-2502", "Memorial Day 30% Sitewide", "Percent off", -540, 4, 30, None, None, 1.6),
    ("PR-2503", "Summer Sale 30% Spring/Summer", "Percent off", -490, 14, 30, None, "SS", 1.5),
    ("PR-2504", "Back to School Denim 20%", "Percent off", -460, 14, 20, 105, None, 1.4),
    ("PR-2505", "Black Friday 40% Sitewide", "Percent off", -352, 5, 40, None, None, 1.9),
    ("PR-2506", "Holiday Knitwear 25%", "Percent off", -335, 12, 25, 102, None, 1.45),
    ("PR-2601", "New Year Extra 20% Clearance", "Clearance", -318, 14, 20, None, "markdown", 1.3),
    ("PR-2602", "Spring Refresh 25% Tops & Dresses", "Percent off", -240, 10, 25, 103, None, 1.5),
    ("PR-2603", "Memorial Day 30% Sitewide", "Percent off", -173, 4, 30, None, None, 1.6),
    ("PR-2604", "Summer Sale 30% Spring/Summer", "Percent off", -125, 14, 30, None, "SS", 1.5),
    ("PR-2605", "BOGO 50% Basic Tees & Tanks", "BOGO", -66, 21, 25, 103, "basic", 1.9),
]
BOGO_PROMO = "PR-2605"

# Storyline styles (resolved by name in the generator)
OVERBOUGHT = ("Outerwear", "SS")             # spring outerwear bought at ~2.6x demand
RETURN_PROBLEM_STYLE = "Marlow Wrap Dress"   # fit issue online
TRANSFER_STYLE = "Alpine Cable Crewneck"     # allocated evenly, sells out in cold stores

FIRST_NAMES = ["Emma", "Olivia", "Ava", "Sophia", "Mia", "Isabella", "Harper", "Amelia", "Evelyn", "Abigail",
               "Liam", "Noah", "Ethan", "Mason", "Lucas", "Logan", "James", "Aiden", "Elijah", "Benjamin",
               "Grace", "Chloe", "Zoe", "Lily", "Nora", "Riley", "Layla", "Ella", "Hannah", "Aria"]
LAST_NAMES = ["Smith", "Johnson", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Wilson", "Anderson",
              "Taylor", "Thomas", "Moore", "Jackson", "Martin", "Lee", "Thompson", "White", "Harris", "Clark",
              "Lewis", "Walker", "Hall", "Allen", "Young", "King", "Wright", "Scott", "Green", "Baker", "Nelson"]
