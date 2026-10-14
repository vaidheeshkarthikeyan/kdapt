"""
Static reference data for the synthetic supply-chain demo (Sage 200-style).

Every company, factory, customer and product name here is fictional.
Ports and countries are real so lead times and transit legs are plausible.
"""

from __future__ import annotations

# ── Product groups ──────────────────────────────────────────────────────────
# code, name, seasonality profile, share of SKUs, raw materials (code, kg/unit range)
PRODUCT_GROUPS = [
    ("KIT", "Kitchenware", "general", 0.17, [("SS304", (0.2, 1.2)), ("PP", (0.1, 0.4))]),
    ("LAU", "Laundry", "winter_mild", 0.09, [("ALU", (0.5, 2.5)), ("PP", (0.2, 0.8))]),
    ("STO", "Storage & Organisation", "storage", 0.12, [("PP", (0.3, 2.0))]),
    ("CLN", "Cleaning", "general", 0.10, [("PP", (0.1, 0.5)), ("PES", (0.05, 0.3))]),
    ("ELE", "Small Electricals", "general_q4", 0.10, [("ABS", (0.3, 1.5)), ("CU", (0.05, 0.4))]),
    ("HTG", "Heating & Comfort", "heating", 0.06, [("ABS", (0.5, 2.0)), ("CU", (0.1, 0.6)), ("PES", (0.2, 1.0))]),
    ("XMS", "Christmas & Seasonal", "christmas", 0.12, [("PVC", (0.1, 0.6)), ("CU", (0.02, 0.2)), ("GLS", (0.05, 0.4))]),
    ("GDN", "Garden & Outdoor", "garden", 0.08, [("PP", (0.2, 1.5)), ("ABS", (0.1, 0.5))]),
    ("BTH", "Bathroom", "general", 0.08, [("BAM", (0.2, 1.0)), ("COT", (0.2, 0.8)), ("PP", (0.1, 0.3))]),
    ("DEC", "Home Decor", "general_q4", 0.08, [("GLS", (0.2, 1.5)), ("CER", (0.3, 1.5))]),
]

# Base products per group: (name, unit cost GBP range, base weekly demand multiplier)
BASE_PRODUCTS = {
    "KIT": [("Stainless Steel Mixing Bowl", (1.8, 4.5), 1.0), ("Non-Stick Frying Pan", (3.5, 8.0), 1.3),
            ("Saucepan Set", (9.0, 18.0), 0.6), ("Kitchen Utensil Set", (2.5, 6.0), 1.0),
            ("Glass Food Storage Container", (1.5, 4.0), 1.2), ("Chopping Board", (1.2, 3.5), 1.1),
            ("Cutlery Drainer", (1.5, 3.5), 0.8), ("Measuring Jug", (0.8, 2.0), 0.9),
            ("Baking Tray", (1.5, 3.5), 1.0), ("Knife Block Set", (6.0, 14.0), 0.5),
            ("Salad Spinner", (2.0, 4.5), 0.6), ("Dish Rack", (3.0, 7.0), 0.8),
            ("Lunch Box", (1.0, 2.8), 1.3), ("Spice Rack", (2.5, 6.0), 0.5), ("Colander", (1.2, 3.0), 0.8)],
    "LAU": [("Folding Clothes Airer", (5.0, 12.0), 1.0), ("Heated Clothes Airer", (18.0, 32.0), 0.4),
            ("Laundry Basket", (2.0, 5.0), 1.1), ("Ironing Board", (7.0, 15.0), 0.5),
            ("Clothes Pegs", (0.6, 1.8), 1.4), ("Rotary Washing Line", (9.0, 20.0), 0.3),
            ("Peg Bag", (0.8, 2.0), 0.8), ("Over Door Hanger", (1.2, 3.0), 0.7), ("Pop-Up Laundry Hamper", (1.5, 3.5), 0.9)],
    "STO": [("Clear Storage Box", (1.0, 4.5), 1.3), ("Vacuum Storage Bags", (2.0, 5.0), 1.0),
            ("Under Bed Storage Box", (3.0, 7.0), 0.8), ("Stacking Drawer Unit", (8.0, 18.0), 0.4),
            ("Shoe Organiser", (2.5, 6.0), 0.7), ("Fabric Storage Cube", (1.5, 3.5), 1.1),
            ("Wardrobe Organiser", (3.0, 7.0), 0.6), ("Wheeled Storage Trolley", (9.0, 20.0), 0.4),
            ("Plastic Storage Basket", (0.8, 2.2), 1.2), ("Garage Shelving Unit", (14.0, 30.0), 0.2)],
    "CLN": [("Microfibre Cloths", (0.6, 2.0), 1.6), ("Spin Mop and Bucket", (5.0, 11.0), 0.9),
            ("Toilet Brush Set", (1.0, 3.0), 1.0), ("Dustpan and Brush", (0.8, 2.2), 1.1),
            ("Window Squeegee", (1.0, 2.5), 0.7), ("Cleaning Caddy", (1.5, 3.5), 0.6),
            ("Extendable Duster", (1.2, 3.0), 0.8), ("Scrubbing Brush", (0.5, 1.5), 1.0),
            ("Rubber Gloves", (0.4, 1.2), 1.4), ("Lint Roller", (0.5, 1.5), 1.0)],
    "ELE": [("2-Slice Toaster", (6.0, 12.0), 0.9), ("Electric Kettle", (6.0, 14.0), 1.0),
            ("Hand Blender", (5.0, 11.0), 0.7), ("Air Fryer", (18.0, 38.0), 0.8),
            ("Sandwich Toaster", (6.0, 12.0), 0.5), ("Digital Kitchen Scale", (3.0, 7.0), 0.8),
            ("Hair Dryer", (5.0, 12.0), 0.6), ("Cordless Handheld Vacuum", (14.0, 30.0), 0.5),
            ("LED Desk Lamp", (4.0, 9.0), 0.6), ("Extension Lead", (2.0, 5.0), 1.2)],
    "HTG": [("Oil Filled Radiator", (16.0, 32.0), 0.6), ("Electric Heated Throw", (10.0, 22.0), 0.9),
            ("Fan Heater", (6.0, 13.0), 0.9), ("Hot Water Bottle", (0.8, 2.0), 1.2),
            ("Electric Blanket", (9.0, 18.0), 0.7), ("Draught Excluder", (1.0, 3.0), 0.8),
            ("Heated Foot Warmer", (6.0, 12.0), 0.4), ("Ceramic Heater", (12.0, 24.0), 0.5)],
    "XMS": [("LED String Lights", (1.5, 6.0), 1.4), ("Christmas Baubles", (1.0, 4.0), 1.2),
            ("Artificial Christmas Tree", (12.0, 45.0), 0.5), ("Christmas Wreath", (3.0, 9.0), 0.6),
            ("Light Up Reindeer", (8.0, 22.0), 0.3), ("Advent Calendar Box", (3.0, 8.0), 0.5),
            ("Christmas Tree Skirt", (2.0, 5.0), 0.5), ("Tinsel Garland", (0.5, 1.5), 1.1),
            ("Window Light Silhouette", (3.0, 8.0), 0.5), ("Gift Wrap Organiser", (2.0, 5.0), 0.4)],
    "GDN": [("Solar Stake Lights", (1.5, 5.0), 1.3), ("Garden Hose Reel", (8.0, 18.0), 0.5),
            ("Plant Pot Set", (2.0, 6.0), 1.0), ("Bird Feeder", (1.5, 4.0), 0.8),
            ("Garden Kneeler", (3.0, 7.0), 0.4), ("Watering Can", (1.5, 4.0), 0.7),
            ("Outdoor Festoon Lights", (5.0, 14.0), 0.6), ("Garden Tool Set", (4.0, 10.0), 0.5)],
    "BTH": [("Bamboo Bath Mat", (2.0, 5.0), 0.9), ("Shower Caddy", (2.0, 5.0), 0.9),
            ("Cotton Bath Towel", (2.0, 5.0), 1.2), ("Toilet Roll Holder", (1.5, 4.0), 0.8),
            ("Shower Curtain", (1.5, 4.0), 0.8), ("Bathroom Bin", (1.5, 4.0), 0.7),
            ("Soap Dispenser", (0.8, 2.5), 1.0), ("Bath Pillow", (1.5, 4.0), 0.4)],
    "DEC": [("Ceramic Vase", (2.0, 7.0), 0.7), ("Photo Frame", (1.0, 4.0), 1.0),
            ("Glass Candle Holder", (1.0, 3.5), 0.9), ("Wall Mirror", (6.0, 18.0), 0.4),
            ("Faux Plant", (2.0, 7.0), 0.8), ("Scented Candle Set", (2.0, 5.0), 1.1),
            ("Decorative Cushion", (2.0, 5.0), 1.0), ("Table Lamp", (6.0, 15.0), 0.5)],
}

# Variant dimensions appended to base names to produce unique SKUs.
VARIANTS = {
    "size": ["Small", "Medium", "Large", "XL", "20cm", "24cm", "28cm", "32cm", "10L", "20L", "32L", "45L", "60L"],
    "colour": ["Black", "White", "Grey", "Silver", "Sage Green", "Navy", "Cream", "Charcoal", "Blush Pink", "Copper"],
    "pack": ["Single", "2 Pack", "3 Pack", "4 Pack", "6 Pack", "10 Pack"],
}

# ── Raw materials ───────────────────────────────────────────────────────────
# code, name, unit, price GBP per kg at index 100, monthly price-path shape
RAW_MATERIALS = [
    ("PP", "Polypropylene (PP)", "kg", 1.05, "spike"),      # demo: +~22% in the last 3 months
    ("ABS", "ABS Plastic", "kg", 1.55, "flat"),
    ("SS304", "Stainless Steel 304", "kg", 2.40, "mild_up"),
    ("ALU", "Aluminium", "kg", 2.10, "flat"),
    ("CU", "Copper Wire", "kg", 7.80, "rising"),            # demo: steady rise
    ("COT", "Cotton", "kg", 1.90, "flat"),
    ("PES", "Polyester Microfibre", "kg", 1.30, "flat"),
    ("GLS", "Glass", "kg", 0.55, "flat"),
    ("CER", "Ceramic", "kg", 0.60, "flat"),
    ("BAM", "Bamboo", "kg", 0.85, "mild_up"),
    ("PVC", "PVC", "kg", 0.95, "flat"),
]

# ── Factories (purchase-ledger suppliers) ───────────────────────────────────
# account, name, country, city, port of loading, groups supplied, production days,
# transit days, base on-time rate, reject rate, price factor, monthly capacity (units),
# demo storyline flag
FACTORIES = [
    ("NBH001", "Ningbo Hengda Plastics Co.", "China", "Ningbo", "Ningbo", ["STO", "CLN", "KIT", "GDN"], 30, 38, 0.93, 0.010, 0.92, 90000, "deteriorating"),
    ("NBS002", "Ningbo Silverline Housewares", "China", "Ningbo", "Ningbo", ["KIT", "LAU", "STO"], 35, 38, 0.90, 0.012, 1.00, 60000, None),
    ("SZE003", "Shenzhen Everbright Electrical", "China", "Shenzhen", "Yantian", ["ELE", "HTG", "XMS"], 40, 36, 0.88, 0.018, 0.95, 50000, "copper_low"),
    ("SZL004", "Shenzhen Lumina Lighting Ltd", "China", "Shenzhen", "Yantian", ["XMS", "GDN", "DEC"], 35, 36, 0.86, 0.015, 0.97, 70000, None),
    ("GZH005", "Guangzhou Homecraft Industrial", "China", "Guangzhou", "Nansha", ["KIT", "CLN", "BTH", "DEC"], 30, 37, 0.91, 0.011, 0.98, 65000, None),
    ("SHM006", "Shanghai Meridian Metalware", "China", "Shanghai", "Shanghai", ["KIT", "LAU"], 38, 40, 0.94, 0.008, 1.06, 40000, None),
    ("YWF007", "Yiwu Festive Decorations Co.", "China", "Yiwu", "Ningbo", ["XMS", "DEC"], 28, 38, 0.84, 0.020, 0.90, 80000, "xmas_late"),
    ("XMT008", "Xiamen Tidewater Textiles", "China", "Xiamen", "Xiamen", ["BTH", "HTG", "CLN"], 32, 39, 0.89, 0.014, 0.96, 45000, None),
    ("ZJA009", "Zhejiang Apex Appliances", "China", "Cixi", "Ningbo", ["ELE", "HTG"], 42, 38, 0.92, 0.012, 1.02, 35000, None),
    ("DGP010", "Dongguan Pinnacle Plastics", "China", "Dongguan", "Yantian", ["STO", "GDN", "CLN"], 28, 36, 0.87, 0.016, 0.94, 75000, None),
    ("VNH011", "Saigon Harmony Manufacturing", "Vietnam", "Binh Duong", "Ho Chi Minh City", ["STO", "KIT", "BTH", "CLN"], 30, 32, 0.95, 0.009, 1.04, 55000, "reliable_alt"),
    ("VNB012", "Haiphong Bamboo & Home JSC", "Vietnam", "Hai Phong", "Hai Phong", ["BTH", "DEC", "KIT"], 34, 34, 0.93, 0.010, 1.01, 30000, None),
    ("VNE013", "Mekong Electric Components", "Vietnam", "Dong Nai", "Ho Chi Minh City", ["ELE", "XMS"], 38, 32, 0.91, 0.013, 1.05, 28000, None),
    ("INC014", "Moradabad Crafted Metals Pvt", "India", "Moradabad", "Mundra", ["DEC", "KIT"], 40, 26, 0.85, 0.017, 0.93, 25000, None),
    ("INT015", "Coimbatore Cotton Mills Pvt", "India", "Coimbatore", "Chennai", ["BTH", "HTG"], 35, 27, 0.88, 0.015, 0.92, 40000, None),
    ("TRP016", "Anatolia Plastik Sanayi", "Turkey", "Istanbul", "Ambarli", ["STO", "CLN", "LAU"], 20, 14, 0.94, 0.010, 1.12, 30000, "nearshore"),
    ("TRT017", "Bursa Home Textiles A.S.", "Turkey", "Bursa", "Gemlik", ["BTH", "HTG"], 22, 13, 0.92, 0.011, 1.10, 25000, None),
    ("PLM018", "Vistula Metal Works Sp. z o.o.", "Poland", "Lodz", "Road freight", ["LAU", "KIT", "GDN"], 18, 4, 0.96, 0.007, 1.18, 20000, "nearshore"),
    ("CZG019", "Bohemia Glassworks s.r.o.", "Czech Republic", "Jablonec", "Road freight", ["DEC", "XMS"], 21, 5, 0.95, 0.009, 1.22, 15000, None),
    ("NBX020", "Ningbo Xinhe Christmas Products", "China", "Ningbo", "Ningbo", ["XMS"], 30, 38, 0.90, 0.013, 0.93, 90000, None),
    ("SZG021", "Shenzhen Greenleaf Garden Tech", "China", "Shenzhen", "Yantian", ["GDN", "XMS"], 32, 36, 0.89, 0.014, 0.96, 40000, None),
    ("TJS022", "Tianjin Steelhome Products", "China", "Tianjin", "Tianjin", ["LAU", "STO", "KIT"], 36, 42, 0.90, 0.012, 0.99, 50000, None),
]

PORTS_OF_DISCHARGE = ["Felixstowe", "Southampton", "London Gateway"]
VESSELS = ["MV Northern Star", "MV Pacific Dawn", "MV Coral Meridian", "MV Atlantic Crest", "MV Jade Horizon",
           "MV Silver Monsoon", "MV Eastern Promise", "MV Harbour Light", "MV Ocean Lantern", "MV Golden Tide",
           "MV Blue Kestrel", "MV Iron Compass"]

# ── Warehouses ──────────────────────────────────────────────────────────────
WAREHOUSES = [
    ("WH-NTH", "Northern Distribution Centre", "Manchester", 0.65),
    ("WH-MID", "Midlands Distribution Centre", "Birmingham", 0.35),
]

# ── Customers (sales-ledger accounts): name, channel, relative size ─────────
CUSTOMERS = [
    ("Northgate Discount Stores", "Discount Retailer", 9), ("ValueHome Retail Group", "Discount Retailer", 8),
    ("Brightmart Bargains", "Discount Retailer", 7), ("PoundWise Stores", "Discount Retailer", 6),
    ("HomeSaver Outlets", "Discount Retailer", 5), ("Freshway Supermarkets", "Supermarket", 8),
    ("Greenfield Grocers", "Supermarket", 6), ("CityBasket Foods", "Supermarket", 4),
    ("Marketline Online", "Online Marketplace", 9), ("ClickNest Direct", "Online Marketplace", 6),
    ("ParcelPost Shop", "Online Marketplace", 4), ("Harrowgate & Finch", "Department Store", 3),
    ("Westbury Department Stores", "Department Store", 3), ("Castleford Home & Garden", "Garden Centre", 4),
    ("Willow Lane Garden Centres", "Garden Centre", 3), ("Trade Supply Wholesale", "Wholesale", 5),
    ("Midshire Cash & Carry", "Wholesale", 4), ("Emerald Isle Retail", "Export", 3),
    ("Nordhaus Handel GmbH", "Export", 3), ("Benelux Home Supplies BV", "Export", 2),
    ("Corner Hardware Co-op", "Independent", 2), ("Hearth & Home Independents", "Independent", 2),
    ("BudgetBox Stores", "Discount Retailer", 4), ("Riverside Homewares", "Independent", 1),
    ("Seaside Variety Stores", "Independent", 1), ("Kingsway Pharmacy & Home", "Supermarket", 2),
    ("Highstreet Living", "Department Store", 2), ("ShopSmart Express", "Online Marketplace", 3),
]

# Default planning parameters (seeded into kdapt_plan.planning_parameter).
# name, value, unit, description
PLANNING_PARAMETERS = [
    ("service_level", 0.95, "ratio", "Target cycle service level used for safety stock (z-score)."),
    ("review_period_weeks", 2, "weeks", "How often purchasing reviews and places orders."),
    ("planning_horizon_weeks", 26, "weeks", "How far ahead demand is forecast and stock projected."),
    ("order_cover_weeks", 8, "weeks", "Weeks of forecast demand a new order should cover after it lands."),
    ("excess_cover_weeks", 26, "weeks", "Weeks of supply above which a SKU is flagged as excess stock."),
    ("low_cover_weeks", 4, "weeks", "Weeks of supply below which a SKU is flagged at risk."),
    ("late_shipment_days", 7, "days", "Shipment delay (days past original ETA) that raises a red flag."),
    ("on_time_tolerance_days", 3, "days", "Receipts within this many days of the promised date count as on time."),
    ("supplier_decline_points", 15, "pct points", "Drop in recent on-time % vs the prior year that flags a supplier."),
    ("material_price_rise_pct", 15, "pct", "3-month raw material price rise that flags a cost risk."),
    ("weight_price", 0.30, "weight", "Factory recommendation weight: unit price."),
    ("weight_lead_time", 0.20, "weight", "Factory recommendation weight: total lead time."),
    ("weight_on_time", 0.25, "weight", "Factory recommendation weight: on-time delivery history."),
    ("weight_quality", 0.15, "weight", "Factory recommendation weight: quality (receipt reject rate)."),
    ("weight_material", 0.10, "weight", "Factory recommendation weight: raw material availability at the factory."),
]
