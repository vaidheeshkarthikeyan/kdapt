"""
Static reference data for the Manufacturing demo (Dynamics AX 2012-style).

Company: Ridgeline Flow Systems, Dayton OH: industrial pumps, valves and
pump-and-motor packages. Every company, vendor, customer and product name is
fictional. All money is USD; weights in lb.
"""

from __future__ import annotations

COMPANY = "Ridgeline Flow Systems"

# Material codes used by finished goods and castings.
MATERIALS = {
    "CI": "Cast Iron",
    "DI": "Ductile Iron",
    "CS": "Carbon Steel",
    "SS": "316 Stainless Steel",
}

# ── Finished-good families ──────────────────────────────────────────────────
# code, name, item group, route template, size list, material list, extra
# variant list, base price range (USD), base weekly demand, primary CNC
FAMILIES = [
    ("ESP", "End-Suction Pump", "Pumps", "pump", ["1.5x1-6", "2x1.5-8", "3x2-10", "4x3-10", "6x4-13"],
     ["CI", "DI", "SS"], [None], (1800, 9500), 2.2, "CNC-04"),
    ("VMS", "Vertical Multistage Pump", "Pumps", "pump", ["5 GPM", "10 GPM", "20 GPM"],
     ["CI", "SS"], ["3-stage", "5-stage", "8-stage", "12-stage"], (2400, 12500), 1.1, "CNC-02"),
    ("SMP", "Submersible Sump Pump", "Pumps", "pump", ["0.5 HP", "1 HP", "2 HP", "3 HP", "5 HP"],
     ["CI", "SS"], [None], (650, 3900), 2.8, "CNC-03"),
    ("SPL", "Split-Case Pump", "Pumps", "pump", ["6x5", "8x6", "10x8", "12x10"],
     ["DI", "SS"], [None], (14000, 46000), 0.45, "CNC-04"),
    ("BLV", "Ball Valve", "Valves", "valve", ['1/2"', '3/4"', '1"', '1-1/2"', '2"', '3"', '4"'],
     ["CS", "SS"], ["Threaded", "Flanged"], (95, 2600), 6.5, "CNC-01"),
    ("GTV", "Gate Valve", "Valves", "valve", ['2"', '3"', '4"', '6"', '8"', '10"'],
     ["CS", "DI", "SS"], [None], (420, 7800), 2.4, "CNC-05"),
    ("BFV", "Butterfly Valve", "Valves", "valve", ['3"', '4"', '6"', '8"', '10"', '12"', '14"'],
     ["DI", "SS"], ["Lug", "Wafer"], (260, 5200), 3.1, "CNC-05"),
    ("CKV", "Check Valve", "Valves", "valve", ['2"', '3"', '4"', '6"', '8"'],
     ["CI", "SS"], ["Swing", "Wafer"], (210, 4600), 2.6, "CNC-01"),
    ("PRV", "Pressure Relief Valve", "Valves", "valve", ['1/2"', '3/4"', '1"', '1-1/2"', '2"'],
     ["CS", "SS"], ["50 psi", "150 psi", "300 psi"], (180, 1900), 3.4, "CNC-02"),
    ("PKG", "Pump & Motor Package", "Packages", "package", ["ESP 3x2-10", "ESP 4x3-10", "ESP 6x4-13", "SPL 8x6", "SPL 10x8"],
     ["CI", "DI", "SS"], ["10 HP", "25 HP", "50 HP"], (6500, 68000), 0.55, None),
]

# Which pump a package is built around (family code, size text inside the package size label).
PACKAGE_PUMP = {"ESP 3x2-10": ("ESP", "3x2-10"), "ESP 4x3-10": ("ESP", "4x3-10"), "ESP 6x4-13": ("ESP", "6x4-13"),
                "SPL 8x6": ("SPL", "8x6"), "SPL 10x8": ("SPL", "10x8")}

# ── Work centers (WrkCtrTable) ──────────────────────────────────────────────
# id, name, group, hourly rate USD, capacity hours per week
WORK_CENTERS = [
    ("CNC-01", "Haas VF-4 machining center", "Machining", 145, 80),
    ("CNC-02", "Mazak VCN-530 machining center", "Machining", 150, 80),
    ("CNC-03", "Okuma MB-46 machining center", "Machining", 140, 80),
    ("CNC-04", "DMG Mori NHX-5000 horizontal mill", "Machining", 185, 80),
    ("CNC-05", "Doosan DNM-6700 machining center", "Machining", 150, 80),
    ("LTH-01", "Okuma LB-3000 CNC lathe", "Turning", 125, 80),
    ("LTH-02", "Haas ST-30 CNC lathe", "Turning", 120, 80),
    ("DBR-01", "Deburr and wash cell", "Finishing", 70, 80),
    ("WLD-01", "Baseplate welding cell", "Fabrication", 95, 40),
    ("ASM-01", "Pump assembly line", "Assembly", 85, 80),
    ("ASM-02", "Valve assembly line", "Assembly", 80, 80),
    ("TST-01", "Hydrostatic and performance test stand", "Test", 110, 80),
    ("PNT-01", "Powder coat / paint line", "Finishing", 90, 80),
    ("PCK-01", "Crating and packing", "Shipping", 60, 80),
]

# Route templates: (operation number, work center or "{cnc}" for the family's
# primary machine, setup hours, run hours per unit range, applies to SS?)
ROUTES = {
    "pump": [(10, "{cnc}", 1.5, (0.55, 1.6), True), (20, "LTH-01", 0.8, (0.30, 0.9), True),
             (30, "DBR-01", 0.2, (0.10, 0.25), True), (40, "ASM-01", 0.5, (0.60, 1.8), True),
             (50, "TST-01", 0.3, (0.35, 0.9), True), (60, "PNT-01", 0.4, (0.30, 0.8), False),
             (70, "PCK-01", 0.1, (0.15, 0.4), True)],
    "valve": [(10, "{cnc}", 1.0, (0.20, 0.9), True), (20, "LTH-02", 0.6, (0.10, 0.5), True),
              (30, "DBR-01", 0.2, (0.05, 0.15), True), (40, "ASM-02", 0.3, (0.15, 0.6), True),
              (50, "TST-01", 0.2, (0.08, 0.3), True), (60, "PNT-01", 0.3, (0.12, 0.35), False),
              (70, "PCK-01", 0.1, (0.05, 0.2), True)],
    "package": [(10, "WLD-01", 1.0, (1.2, 3.0), True), (20, "ASM-01", 0.8, (2.0, 4.5), True),
                (30, "TST-01", 0.5, (1.0, 2.0), True), (40, "PNT-01", 0.5, (0.8, 1.6), False),
                (50, "PCK-01", 0.3, (0.5, 1.0), True)],
}

# ── Vendors (VendTable) ─────────────────────────────────────────────────────
# account, name, city/state, category, lead time days, on-time rate, storyline flag
VENDORS = [
    ("V1001", "Great Lakes Castings Inc.", "Toledo, OH", "Castings", 21, 0.92, "deteriorating"),
    ("V1002", "Ohio Valley Foundry", "Portsmouth, OH", "Castings", 28, 0.90, "alternate"),
    ("V1003", "Pacific Precision Castings", "Tacoma, WA", "Castings", 35, 0.93, None),
    ("V1004", "Midwest Alloy Supply", "Gary, IN", "Bar & Plate", 10, 0.95, None),
    ("V1005", "Summit Electric Motors", "Fort Wayne, IN", "Motors", 28, 0.88, None),
    ("V1006", "SealTech Industries", "Erie, PA", "Seals", 14, 0.94, None),
    ("V1007", "Precision Bearing Co.", "Cleveland, OH", "Bearings", 12, 0.96, None),
    ("V1008", "Buckeye Fastener Supply", "Columbus, OH", "Fasteners", 7, 0.97, None),
    ("V1009", "Lakeshore Coatings", "Grand Rapids, MI", "Coatings", 7, 0.95, None),
    ("V1010", "Miami Valley Crating", "Dayton, OH", "Packaging", 5, 0.97, None),
    ("V1011", "Keystone Motor Supply", "Allentown, PA", "Motors", 35, 0.91, None),
]

# Casting vendor by material: preferred, alternate
CASTING_VENDOR = {"CI": ("V1001", "V1002"), "DI": ("V1001", "V1002"), "CS": ("V1001", "V1002"),
                  "SS": ("V1003", "V1002")}

# ── Customers (CustTable): name, customer group, state, relative size ──────
CUSTOMERS = [
    ("Apex Fluid Systems", "OEM", "WI", 9),            # storyline: order surge
    ("Hydromax Equipment Co.", "OEM", "MN", 5),
    ("Clearwater Process Skids", "OEM", "TX", 4),
    ("Midwest Pump & Valve Supply", "Distributor", "IL", 8),
    ("Gulf Coast Industrial Supply", "Distributor", "LA", 7),
    ("Rocky Mountain Flow Products", "Distributor", "CO", 5),
    ("Atlantic Process Equipment", "Distributor", "NJ", 6),
    ("Pacific Valve & Fitting", "Distributor", "CA", 6),
    ("Carolina Water Works Supply", "Distributor", "NC", 4),
    ("Great Plains Ag Supply", "Distributor", "NE", 3),
    ("Northern Industrial Distributors", "Distributor", "MI", 5),
    ("Bluebonnet Pipe & Supply", "Distributor", "TX", 4),
    ("Cascade Engineering Contractors", "EPC Contractor", "WA", 3),
    ("Keystone Mechanical Contractors", "EPC Contractor", "PA", 4),
    ("Sunbelt Design-Build Group", "EPC Contractor", "AZ", 3),
    ("City of Riverton Water Utility", "Municipal", "OH", 3),
    ("Metro County Wastewater Authority", "Municipal", "GA", 3),
    ("Lake Erie Regional Water", "Municipal", "NY", 2),
    ("Permian Basin Operating Co.", "Oil & Gas", "TX", 4),
    ("Bakken Field Services", "Oil & Gas", "ND", 2),
    ("Prairie Gold Foods", "Food & Beverage", "IA", 2),
    ("Sierra Bottling Company", "Food & Beverage", "NV", 2),
    ("Heartland Ethanol Partners", "Process Industry", "KS", 3),
    ("Tri-State Chemical Corp.", "Process Industry", "KY", 3),
    ("Evergreen Paper Mills", "Process Industry", "OR", 2),
    ("Delta Power Cooperative", "Power Generation", "MS", 2),
]
OEM_SURGE_CUSTOMER = "Apex Fluid Systems"

# ── Raw-material price index (monthly, USD per lb at index 100) ─────────────
# code, name, price per lb, shape
PRICE_INDEX = [
    ("SS316", "316 Stainless Steel", 2.85, "surge"),   # +~18% over the last 6 months
    ("CS", "Carbon Steel", 0.62, "flat"),
    ("DI", "Ductile Iron", 0.55, "mild_up"),
    ("CI", "Gray Cast Iron", 0.48, "flat"),
    ("CU", "Copper", 4.10, "mild_up"),
]
MATERIAL_INDEX = {"CI": "CI", "DI": "DI", "CS": "CS", "SS": "SS316"}

DOWNTIME_REASONS = ["Breakdown", "Changeover", "Waiting for material", "No operator", "Planned maintenance",
                    "Quality hold"]
