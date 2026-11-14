"""
Static reference data for the synthetic supply-chain demo (Sage-style ERP).

Company: Harbor & Hearth Home Goods, a US homewares importer/distributor in
New Jersey selling to US retailers. Every company, factory, customer and
product name here is fictional. Ports and countries are real so lead times
and transit legs are plausible. All money is USD.
"""

from __future__ import annotations

# Unit-cost ranges below were first written in GBP; costs are converted to USD
# with this factor when the catalog is loaded (see _to_usd at the bottom).
COST_FACTOR_USD = 1.30

# ── Product groups ──────────────────────────────────────────────────────────
# code, name, seasonality profile, share of SKUs, raw materials (code, kg/unit range)
PRODUCT_GROUPS = [
    ("KIT", "Kitchenware", "general", 0.17, [("SS304", (0.2, 1.2)), ("PP", (0.1, 0.4))]),
    ("LAU", "Laundry", "winter_mild", 0.09, [("ALU", (0.5, 2.5)), ("PP", (0.2, 0.8))]),
    ("STO", "Storage & Organization", "storage", 0.12, [("PP", (0.3, 2.0))]),
    ("CLN", "Cleaning", "general", 0.10, [("PP", (0.1, 0.5)), ("PES", (0.05, 0.3))]),
    ("ELE", "Small Appliances", "general_q4", 0.10, [("ABS", (0.3, 1.5)), ("CU", (0.05, 0.4))]),
    ("HTG", "Heating & Comfort", "heating", 0.06, [("ABS", (0.5, 2.0)), ("CU", (0.1, 0.6)), ("PES", (0.2, 1.0))]),
    ("XMS", "Christmas & Holiday", "christmas", 0.12, [("PVC", (0.1, 0.6)), ("CU", (0.02, 0.2)), ("GLS", (0.05, 0.4))]),
    ("GDN", "Garden & Patio", "garden", 0.08, [("PP", (0.2, 1.5)), ("ABS", (0.1, 0.5))]),
    ("BTH", "Bath", "general", 0.08, [("BAM", (0.2, 1.0)), ("COT", (0.2, 0.8)), ("PP", (0.1, 0.3))]),
    ("DEC", "Home Decor", "general_q4", 0.08, [("GLS", (0.2, 1.5)), ("CER", (0.3, 1.5))]),
]

# Base products per group: (name, unit cost range, base weekly demand multiplier)
BASE_PRODUCTS = {
    "KIT": [("Stainless Steel Mixing Bowl", (1.8, 4.5), 1.0), ("Nonstick Frying Pan", (3.5, 8.0), 1.3),
            ("Saucepan Set", (9.0, 18.0), 0.6), ("Kitchen Utensil Set", (2.5, 6.0), 1.0),
            ("Glass Food Storage Container", (1.5, 4.0), 1.2), ("Cutting Board", (1.2, 3.5), 1.1),
            ("Flatware Caddy", (1.5, 3.5), 0.8), ("Measuring Cup Set", (0.8, 2.0), 0.9),
            ("Baking Sheet", (1.5, 3.5), 1.0), ("Knife Block Set", (6.0, 14.0), 0.5),
            ("Salad Spinner", (2.0, 4.5), 0.6), ("Dish Drying Rack", (3.0, 7.0), 0.8),
            ("Lunch Box", (1.0, 2.8), 1.3), ("Spice Rack", (2.5, 6.0), 0.5), ("Colander", (1.2, 3.0), 0.8)],
    "LAU": [("Folding Drying Rack", (5.0, 12.0), 1.0), ("Heated Drying Rack", (18.0, 32.0), 0.4),
            ("Laundry Basket", (2.0, 5.0), 1.1), ("Ironing Board", (7.0, 15.0), 0.5),
            ("Clothespins", (0.6, 1.8), 1.4), ("Outdoor Clothesline", (9.0, 20.0), 0.3),
            ("Clothespin Bag", (0.8, 2.0), 0.8), ("Over-Door Hanger", (1.2, 3.0), 0.7), ("Pop-Up Laundry Hamper", (1.5, 3.5), 0.9)],
    "STO": [("Clear Storage Bin", (1.0, 4.5), 1.3), ("Vacuum Storage Bags", (2.0, 5.0), 1.0),
            ("Under-Bed Storage Bin", (3.0, 7.0), 0.8), ("Stacking Drawer Unit", (8.0, 18.0), 0.4),
            ("Shoe Organizer", (2.5, 6.0), 0.7), ("Fabric Storage Cube", (1.5, 3.5), 1.1),
            ("Closet Organizer", (3.0, 7.0), 0.6), ("Rolling Storage Cart", (9.0, 20.0), 0.4),
            ("Plastic Storage Basket", (0.8, 2.2), 1.2), ("Garage Shelving Unit", (14.0, 30.0), 0.2)],
    "CLN": [("Microfiber Cloths", (0.6, 2.0), 1.6), ("Spin Mop and Bucket", (5.0, 11.0), 0.9),
            ("Toilet Brush Set", (1.0, 3.0), 1.0), ("Dustpan and Brush", (0.8, 2.2), 1.1),
            ("Window Squeegee", (1.0, 2.5), 0.7), ("Cleaning Caddy", (1.5, 3.5), 0.6),
            ("Extendable Duster", (1.2, 3.0), 0.8), ("Scrub Brush", (0.5, 1.5), 1.0),
            ("Rubber Gloves", (0.4, 1.2), 1.4), ("Lint Roller", (0.5, 1.5), 1.0)],
    "ELE": [("2-Slice Toaster", (6.0, 12.0), 0.9), ("Electric Kettle", (6.0, 14.0), 1.0),
            ("Immersion Blender", (5.0, 11.0), 0.7), ("Air Fryer", (18.0, 38.0), 0.8),
            ("Panini Press", (6.0, 12.0), 0.5), ("Digital Kitchen Scale", (3.0, 7.0), 0.8),
            ("Hair Dryer", (5.0, 12.0), 0.6), ("Cordless Handheld Vacuum", (14.0, 30.0), 0.5),
            ("LED Desk Lamp", (4.0, 9.0), 0.6), ("Power Strip", (2.0, 5.0), 1.2)],
    "HTG": [("Oil-Filled Radiator Heater", (16.0, 32.0), 0.6), ("Electric Heated Throw", (10.0, 22.0), 0.9),
            ("Space Heater", (6.0, 13.0), 0.9), ("Hot Water Bottle", (0.8, 2.0), 1.2),
            ("Electric Blanket", (9.0, 18.0), 0.7), ("Door Draft Stopper", (1.0, 3.0), 0.8),
            ("Heated Foot Warmer", (6.0, 12.0), 0.4), ("Ceramic Heater", (12.0, 24.0), 0.5)],
    "XMS": [("LED String Lights", (1.5, 6.0), 1.4), ("Christmas Ornaments", (1.0, 4.0), 1.2),
            ("Artificial Christmas Tree", (12.0, 45.0), 0.5), ("Christmas Wreath", (3.0, 9.0), 0.6),
            ("Light-Up Reindeer", (8.0, 22.0), 0.3), ("Advent Calendar Box", (3.0, 8.0), 0.5),
            ("Christmas Tree Skirt", (2.0, 5.0), 0.5), ("Tinsel Garland", (0.5, 1.5), 1.1),
            ("Window Light Silhouette", (3.0, 8.0), 0.5), ("Gift Wrap Organizer", (2.0, 5.0), 0.4)],
    "GDN": [("Solar Stake Lights", (1.5, 5.0), 1.3), ("Garden Hose Reel", (8.0, 18.0), 0.5),
            ("Planter Set", (2.0, 6.0), 1.0), ("Bird Feeder", (1.5, 4.0), 0.8),
            ("Garden Kneeler", (3.0, 7.0), 0.4), ("Watering Can", (1.5, 4.0), 0.7),
            ("Patio String Lights", (5.0, 14.0), 0.6), ("Garden Tool Set", (4.0, 10.0), 0.5)],
    "BTH": [("Bamboo Bath Mat", (2.0, 5.0), 0.9), ("Shower Caddy", (2.0, 5.0), 0.9),
            ("Cotton Bath Towel", (2.0, 5.0), 1.2), ("Toilet Paper Holder", (1.5, 4.0), 0.8),
            ("Shower Curtain", (1.5, 4.0), 0.8), ("Bathroom Trash Can", (1.5, 4.0), 0.7),
            ("Soap Dispenser", (0.8, 2.5), 1.0), ("Bath Pillow", (1.5, 4.0), 0.4)],
    "DEC": [("Ceramic Vase", (2.0, 7.0), 0.7), ("Picture Frame", (1.0, 4.0), 1.0),
            ("Glass Candle Holder", (1.0, 3.5), 0.9), ("Wall Mirror", (6.0, 18.0), 0.4),
            ("Faux Plant", (2.0, 7.0), 0.8), ("Scented Candle Set", (2.0, 5.0), 1.1),
            ("Throw Pillow", (2.0, 5.0), 1.0), ("Table Lamp", (6.0, 15.0), 0.5)],
}

# Variant dimensions appended to base names to produce unique SKUs.
VARIANTS = {
    "size": ["Small", "Medium", "Large", "XL", "8 in", "10 in", "12 in", "14 in", "10 qt", "20 qt", "32 qt",
             "45 qt", "60 qt"],
    "colour": ["Black", "White", "Gray", "Silver", "Sage Green", "Navy", "Cream", "Charcoal", "Blush Pink", "Copper"],
    "pack": ["Single", "2 Pack", "3 Pack", "4 Pack", "6 Pack", "10 Pack"],
}

# ── Raw materials ───────────────────────────────────────────────────────────
# code, name, unit, price USD per kg at index 100, monthly price-path shape
RAW_MATERIALS = [
    ("PP", "Polypropylene (PP)", "kg", 1.35, "spike"),      # demo: +~22% in the last 3 months
    ("ABS", "ABS Plastic", "kg", 1.95, "flat"),
    ("SS304", "Stainless Steel 304", "kg", 3.05, "mild_up"),
    ("ALU", "Aluminum", "kg", 2.65, "flat"),
    ("CU", "Copper Wire", "kg", 9.90, "rising"),            # demo: steady rise
    ("COT", "Cotton", "kg", 2.40, "flat"),
    ("PES", "Polyester Microfiber", "kg", 1.65, "flat"),
    ("GLS", "Glass", "kg", 0.70, "flat"),
    ("CER", "Ceramic", "kg", 0.75, "flat"),
    ("BAM", "Bamboo", "kg", 1.10, "mild_up"),
    ("PVC", "PVC", "kg", 1.20, "flat"),
]

# ── Factories (purchase-ledger suppliers) ───────────────────────────────────
# account, name, country, city, port of loading, groups supplied, production days,
# transit days (to the US), base on-time rate, reject rate, price factor,
# monthly capacity (units), demo storyline flag
FACTORIES = [
    ("NBH001", "Ningbo Hengda Plastics Co.", "China", "Ningbo", "Ningbo", ["STO", "CLN", "KIT", "GDN"], 30, 30, 0.93, 0.010, 0.92, 90000, "deteriorating"),
    ("NBS002", "Ningbo Silverline Housewares", "China", "Ningbo", "Ningbo", ["KIT", "LAU", "STO"], 35, 30, 0.90, 0.012, 1.00, 60000, None),
    ("SZE003", "Shenzhen Everbright Electrical", "China", "Shenzhen", "Yantian", ["ELE", "HTG", "XMS"], 40, 28, 0.88, 0.018, 0.95, 50000, "copper_low"),
    ("SZL004", "Shenzhen Lumina Lighting Ltd", "China", "Shenzhen", "Yantian", ["XMS", "GDN", "DEC"], 35, 28, 0.86, 0.015, 0.97, 70000, None),
    ("GZH005", "Guangzhou Homecraft Industrial", "China", "Guangzhou", "Nansha", ["KIT", "CLN", "BTH", "DEC"], 30, 29, 0.91, 0.011, 0.98, 65000, None),
    ("SHM006", "Shanghai Meridian Metalware", "China", "Shanghai", "Shanghai", ["KIT", "LAU"], 38, 31, 0.94, 0.008, 1.06, 40000, None),
    ("YWF007", "Yiwu Festive Decorations Co.", "China", "Yiwu", "Ningbo", ["XMS", "DEC"], 28, 30, 0.84, 0.020, 0.90, 80000, "xmas_late"),
    ("XMT008", "Xiamen Tidewater Textiles", "China", "Xiamen", "Xiamen", ["BTH", "HTG", "CLN"], 32, 30, 0.89, 0.014, 0.96, 45000, None),
    ("ZJA009", "Zhejiang Apex Appliances", "China", "Cixi", "Ningbo", ["ELE", "HTG"], 42, 30, 0.92, 0.012, 1.02, 35000, None),
    ("DGP010", "Dongguan Pinnacle Plastics", "China", "Dongguan", "Yantian", ["STO", "GDN", "CLN"], 28, 28, 0.87, 0.016, 0.94, 75000, None),
    ("VNH011", "Saigon Harmony Manufacturing", "Vietnam", "Binh Duong", "Ho Chi Minh City", ["STO", "KIT", "BTH", "CLN"], 30, 27, 0.95, 0.009, 1.04, 55000, "reliable_alt"),
    ("VNB012", "Haiphong Bamboo & Home JSC", "Vietnam", "Hai Phong", "Hai Phong", ["BTH", "DEC", "KIT"], 34, 29, 0.93, 0.010, 1.01, 30000, None),
    ("VNE013", "Mekong Electric Components", "Vietnam", "Dong Nai", "Ho Chi Minh City", ["ELE", "XMS"], 38, 27, 0.91, 0.013, 1.05, 28000, None),
    ("INC014", "Moradabad Crafted Metals Pvt", "India", "Moradabad", "Mundra", ["DEC", "KIT"], 40, 33, 0.85, 0.017, 0.93, 25000, None),
    ("INT015", "Coimbatore Cotton Mills Pvt", "India", "Coimbatore", "Chennai", ["BTH", "HTG"], 35, 34, 0.88, 0.015, 0.92, 40000, None),
    ("MXP016", "Monterrey Plasticos del Norte S.A. de C.V.", "Mexico", "Monterrey", "Road freight", ["STO", "CLN", "LAU"], 20, 5, 0.94, 0.010, 1.12, 30000, "nearshore"),
    ("MXT017", "Textiles Puebla Hogar S.A.", "Mexico", "Puebla", "Road freight", ["BTH", "HTG"], 22, 6, 0.92, 0.011, 1.10, 25000, None),
    ("MXM018", "Saltillo Metal Works S.A. de C.V.", "Mexico", "Saltillo", "Road freight", ["LAU", "KIT", "GDN"], 18, 4, 0.96, 0.007, 1.18, 20000, "nearshore"),
    ("MXG019", "Vidrio Artesanal de Jalisco", "Mexico", "Guadalajara", "Road freight", ["DEC", "XMS"], 21, 6, 0.95, 0.009, 1.22, 15000, None),
    ("NBX020", "Ningbo Xinhe Christmas Products", "China", "Ningbo", "Ningbo", ["XMS"], 30, 30, 0.90, 0.013, 0.93, 90000, None),
    ("SZG021", "Shenzhen Greenleaf Garden Tech", "China", "Shenzhen", "Yantian", ["GDN", "XMS"], 32, 28, 0.89, 0.014, 0.96, 40000, None),
    ("TJS022", "Tianjin Steelhome Products", "China", "Tianjin", "Tianjin", ["LAU", "STO", "KIT"], 36, 33, 0.90, 0.012, 0.99, 50000, None),
]

PORTS_OF_DISCHARGE = ["Los Angeles / Long Beach", "Savannah", "New York / New Jersey"]
CONGESTED_PORT = "Savannah"            # planted: two containers delayed by congestion here
ROAD_BORDER_CROSSING = "Road - Laredo, TX"
VESSELS = ["MV Northern Star", "MV Pacific Dawn", "MV Coral Meridian", "MV Atlantic Crest", "MV Jade Horizon",
           "MV Silver Monsoon", "MV Eastern Promise", "MV Harbor Light", "MV Ocean Lantern", "MV Golden Tide",
           "MV Blue Kestrel", "MV Iron Compass"]

# ── Warehouses ──────────────────────────────────────────────────────────────
WAREHOUSES = [
    ("WH-EST", "East Coast Distribution Center", "Edison, NJ", 0.62),
    ("WH-WST", "West Coast Distribution Center", "Ontario, CA", 0.38),
]

# ── Customers (sales-ledger accounts): name, channel, relative size, state ──
CUSTOMERS = [
    ("DollarDen Stores", "Discount Retailer", 9, "TN"), ("ValueCorner Retail Group", "Discount Retailer", 8, "OH"),
    ("BrightBuy Bargains", "Discount Retailer", 7, "TX"), ("Thrifty Nickel Stores", "Discount Retailer", 6, "GA"),
    ("HomeSaver Outlets", "Discount Retailer", 5, "PA"), ("FreshFields Markets", "Supermarket", 8, "IL"),
    ("Greenway Grocers", "Supermarket", 6, "NC"), ("Harvest Basket Foods", "Supermarket", 4, "MN"),
    ("ShopRiver Online", "Online Marketplace", 9, "WA"), ("ClickNest Direct", "Online Marketplace", 6, "CA"),
    ("ParcelPal Marketplace", "Online Marketplace", 4, "UT"), ("Hamilton & Reed", "Department Store", 3, "NY"),
    ("Westbrook Department Stores", "Department Store", 3, "MA"), ("Homestead Home & Garden", "Garden Center", 4, "CO"),
    ("Willow Creek Garden Centers", "Garden Center", 3, "OR"), ("TradeLine Wholesale Club", "Wholesale", 5, "NJ"),
    ("Midwest Cash & Carry", "Wholesale", 4, "MO"), ("Maple Leaf Home Retail", "Export", 3, "ON"),
    ("Northern Lights Housewares", "Export", 3, "BC"), ("Casa Bonita Hogar", "Export", 2, "NL"),
    ("Corner Hardware Co-op", "Independent", 2, "WI"), ("Hearth & Home Independents", "Independent", 2, "VT"),
    ("BudgetBox Stores", "Discount Retailer", 4, "AZ"), ("Riverside Homewares", "Independent", 1, "VA"),
    ("Seaside Variety Stores", "Independent", 1, "FL"), ("Kingsway Pharmacy & Home", "Supermarket", 2, "MI"),
    ("Main Street Living", "Department Store", 2, "KY"), ("ShopSmart Express", "Online Marketplace", 3, "NV"),
]
EXPORT_COUNTRY = {"Maple Leaf Home Retail": "Canada", "Northern Lights Housewares": "Canada",
                  "Casa Bonita Hogar": "Mexico"}

# Receivables storyline: this customer's payments have slowed sharply over the
# last ~4 months (several invoices 60-90+ days overdue, account put on hold).
SLOW_PAYER = "ValueCorner Retail Group"

# Default planning parameters (seeded into kdapt_plan.planning_parameter).
# name, value, unit, description
PLANNING_PARAMETERS = [
    ("service_level", 0.95, "ratio", "Target cycle service level used for safety stock (z-score)."),
    ("review_period_weeks", 2, "weeks", "How often purchasing reviews and places orders."),
    ("planning_horizon_weeks", 26, "weeks", "How far ahead demand is forecast and stock projected."),
    ("order_cover_weeks", 8, "weeks", "Weeks of forecast demand a new order should cover after it lands."),
    ("excess_cover_weeks", 26, "weeks", "Weeks of supply above which a SKU is flagged as excess stock."),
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


def _to_usd(products: dict) -> dict:
    return {
        group: [(name, (round(lo * COST_FACTOR_USD, 2), round(hi * COST_FACTOR_USD, 2)), mult)
                for name, (lo, hi), mult in items]
        for group, items in products.items()
    }


BASE_PRODUCTS = _to_usd(BASE_PRODUCTS)
