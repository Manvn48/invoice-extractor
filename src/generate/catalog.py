"""Product catalog for synthetic GST invoices, with BOTH rate regimes.

Each product carries two GST rates:
- old: the rate before 22 Sep 2025 (Notification 1/2017-IT(Rate) as amended)
- new: the rate from 22 Sep 2025 ("GST 2.0", Notification 9/2025-IT(Rate))

Some rates depend on the unit price, not just the HSN, so they're given as a
rule name instead of a number (see price_rule_rate):
- "TEXTILE": apparel / made-ups (Ch. 61, 62, 63)
- "FOOTWEAR": footwear (Ch. 64)

Rates were checked row by row against N1/2017-IT(Rate) (as amended), the
N2/2017 and 10/2025 exemption lists, N9/2025-IT(Rate) and the 56th GST
Council press release annexures. Fly ash bricks were left out: under GST 2.0
they stay at 12% via a special bricks notification, an exception to the
0/5/18/40 slabs.

Compensation cess (old regime only) applied to aerated / caffeinated drinks.
GST 2.0 removed it for these goods; they moved to the 40% de-merit rate.
"""

from __future__ import annotations

from dataclasses import dataclass

GST2_DATE_ISO = "2025-09-22"  # effective date of the new rate schedules


@dataclass(frozen=True)
class Product:
    description: str
    hsn_sac: str
    old: float | str  # rate % before 22 Sep 2025, or a price-rule name
    new: float | str  # rate % from 22 Sep 2025, or a price-rule name
    unit: str | None  # None = lump-sum service, quantity is 1
    lo: float  # unit price range (₹, before tax)
    hi: float
    cess_old: float = 0.0  # compensation cess %, old regime only


def price_rule_rate(rule: str, unit_price: float, new_regime: bool) -> float:
    """Rates that depend on the sale value per piece / pair."""
    if rule == "TEXTILE":
        if new_regime:
            return 5.0 if unit_price <= 2500 else 18.0
        return 5.0 if unit_price <= 1000 else 12.0
    if rule == "FOOTWEAR":
        if new_regime:
            return 5.0 if unit_price <= 2500 else 18.0
        return 12.0 if unit_price <= 1000 else 18.0
    raise ValueError(rule)


def rate_for(p: Product, unit_price: float, new_regime: bool) -> float:
    r = p.new if new_regime else p.old
    return price_rule_rate(r, unit_price, new_regime) if isinstance(r, str) else float(r)


P = Product

CATALOG: dict[str, list[Product]] = {
    "electronics": [
        P("LED Television 32 inch HD Ready", "8528", 18, 18, "Nos", 9500, 15000),
        P("Smart LED TV 43 inch 4K UHD", "85287217", 28, 18, "Nos", 22000, 38000),
        P("QLED Smart TV 55 inch", "85287217", 28, 18, "Nos", 38000, 65000),
        P("Split AC 1.5 Ton 3 Star Inverter", "84151010", 28, 18, "Nos", 30000, 45000),
        P("Window AC 1 Ton 3 Star", "84151010", 28, 18, "Nos", 24000, 32000),
        P("Double Door Refrigerator 253L Frost Free", "84182100", 18, 18, "Nos", 22000, 34000),
        P("Single Door Refrigerator 190L Direct Cool", "84182100", 18, 18, "Nos", 13000, 19000),
        P("Front Load Washing Machine 7 kg", "84501100", 18, 18, "Nos", 26000, 36000),
        P("Top Load Washing Machine 6.5 kg Fully Automatic", "84501100", 18, 18, "Nos", 14000, 20000),
        P("Convection Microwave Oven 25L", "85165000", 18, 18, "Nos", 9000, 15000),
        P("Mixer Grinder 750W with 3 Jars", "85094010", 18, 18, "Nos", 2800, 5500),
        P("Dishwasher 12 Place Settings", "84221100", 28, 18, "Nos", 28000, 42000),
        P("RO+UV Water Purifier 7L", "84212120", 18, 18, "Nos", 9000, 18000),
        P("Ceiling Fan 1200mm BLDC", "84145110", 18, 18, "Nos", 2400, 4500),
        P("Dry Iron 1000W", "85164000", 18, 18, "Nos", 600, 1400),
        P("Smartphone 6GB RAM 128GB", "85171300", 18, 18, "Nos", 11000, 28000),
        P("Bluetooth Neckband Earphones", "85183020", 18, 18, "Nos", 900, 2500),
        P("Smart Watch with BT Calling", "85176290", 18, 18, "Nos", 1500, 5000),
    ],
    "computers": [
        P("Laptop 15.6 inch Core i5 16GB/512GB SSD", "84713010", 18, 18, "Nos", 48000, 72000),
        P("Desktop PC Core i3 8GB RAM 1TB HDD", "84714190", 18, 18, "Nos", 28000, 40000),
        P("24 inch Full HD LED Monitor", "85285200", 18, 18, "Nos", 7500, 12500),
        P("Wireless Keyboard and Mouse Combo", "84716060", 18, 18, "Nos", 900, 2200),
        P("External Hard Disk 1TB USB 3.0", "84717020", 18, 18, "Nos", 3800, 5200),
        P("USB Pen Drive 64GB", "85235100", 18, 18, "Nos", 350, 700),
        P("SSD 512GB SATA", "85235100", 18, 18, "Nos", 2800, 4200),
        P("Monochrome Laser Printer", "84433250", 18, 18, "Nos", 9500, 16000),
        P("Printer Toner Cartridge 88A", "84439959", 18, 18, "Nos", 2000, 4500),
        P("Dual Band Wi-Fi Router AC1200", "85176290", 18, 18, "Nos", 1800, 4000),
        P("UPS 600VA Line Interactive", "85044010", 18, 18, "Nos", 2600, 3800),
        P("Cat6 LAN Cable 305m Box", "85444999", 18, 18, "Box", 6500, 11000),
        P("HDMI Cable 1.5m", "85444299", 18, 18, "Nos", 180, 450),
        P("1080p USB Webcam", "85258900", 18, 18, "Nos", 1400, 3500),
        P("Full HD LCD Projector", "85286200", 28, 18, "Nos", 32000, 55000),
        P("Laptop Backpack 15.6 inch", "42029200", 18, 18, "Nos", 800, 2200),
    ],
    "building_materials": [
        P("OPC 53 Grade Cement 50kg", "25232930", 28, 18, "Bag", 350, 420),
        P("PPC Cement 50kg", "25232910", 28, 18, "Bag", 330, 400),
        P("TMT Steel Bar Fe500D 12mm", "72142090", 18, 18, "Kg", 55, 70),
        P("Binding Wire 18 Gauge", "72172030", 18, 18, "Kg", 70, 95),
        P("Vitrified Floor Tiles 600x600mm (Box of 4)", "69072100", 18, 18, "Box", 650, 1400),
        P("Wall Putty 40kg", "32149090", 18, 18, "Bag", 700, 1100),
        P("Interior Emulsion Paint 20L", "32091090", 18, 18, "Can", 2500, 5000),
        P("Exterior Weatherproof Paint 10L", "32091090", 18, 18, "Can", 3200, 5800),
        P("Waterproofing Compound 20kg", "38244090", 18, 18, "Bkt", 2200, 3800),
        P("Sand Lime Bricks", "68101190", 12, 5, "Nos", 6, 10),
        P("Marble Blocks (Rough Cut)", "25151210", 12, 5, "Sqft", 90, 250),
        P("BWP Plywood 18mm 8x4 ft", "44123100", 18, 18, "Sheet", 2400, 4200),
        P("Flush Door 32mm", "44182000", 18, 18, "Nos", 2500, 5500),
        P("Wall Hung Western WC", "69101000", 18, 18, "Nos", 4500, 12000),
        P("Overhead Water Tank 1000L", "39259010", 18, 18, "Nos", 5500, 8500),
        P("Aluminium Ladder 6 Steps", "76169990", 18, 18, "Nos", 2800, 4800),
    ],
    "hardware": [
        P("PVC Pipe 1 inch 6 kg/cm2", "39172390", 18, 18, "Mtr", 40, 90),
        P("CPVC Pipe 3/4 inch", "39172390", 18, 18, "Mtr", 85, 160),
        P("Mortise Door Lock Set", "83014090", 18, 18, "Nos", 450, 1800),
        P("Padlock 65mm Brass", "83011000", 18, 18, "Nos", 250, 800),
        P("Wood Screws 1.5 inch (Box of 200)", "73181200", 18, 18, "Box", 120, 260),
        P("Stainless Steel Hinges 4 inch (Pair)", "83021090", 18, 18, "Pair", 80, 220),
        P("Hand Tool Kit 25 pcs", "82060000", 18, 18, "Set", 600, 2500),
        P("Hammer 500g", "82052000", 18, 18, "Nos", 180, 450),
        P("Screwdriver Set 6 pcs", "82054000", 18, 18, "Set", 150, 600),
        P("Adjustable Spanner 10 inch", "82041100", 18, 18, "Nos", 220, 550),
        P("Electric Drill Machine 13mm 550W", "84672100", 18, 18, "Nos", 1800, 3800),
        P("Angle Grinder 4 inch 850W", "84672900", 18, 18, "Nos", 2200, 4200),
        P("Measuring Tape 5m", "90178010", 18, 18, "Nos", 90, 300),
        P("Teflon Tape (Pack of 10)", "39191000", 18, 18, "Pkt", 90, 180),
        P("Ball Valve 1 inch Brass", "84818030", 18, 18, "Nos", 350, 900),
        P("Bathroom Shower Set Chrome", "848180", 18, 18, "Set", 1200, 3500),
        # electrical (sold by the same "Electricals & Hardware" shops)
        P("FR Copper Wire 1.5 sqmm 90m", "85444920", 18, 18, "Roll", 1200, 2000),
        P("FR Copper Wire 2.5 sqmm 90m", "85444920", 18, 18, "Roll", 1900, 3100),
        P("Modular Switch 6A 1 Way", "85365090", 18, 18, "Nos", 30, 90),
        P("MCB 32A Double Pole", "85362010", 18, 18, "Nos", 450, 950),
        P("8 Way Distribution Board", "85371000", 18, 18, "Nos", 1200, 2600),
        P("LED Bulb 9W B22", "85395000", 18, 18, "Nos", 80, 150),
        P("LED Tube Light 20W 4ft", "85395000", 18, 18, "Nos", 200, 450),
        P("LED Panel Light 15W Recessed", "94054100", 18, 18, "Nos", 350, 800),
        P("Exhaust Fan 9 inch", "84145990", 18, 18, "Nos", 1100, 2200),
        P("Extension Board 4 Socket with Switch", "85366990", 18, 18, "Nos", 250, 650),
        P("Tubular Inverter Battery 150Ah", "85072000", 28, 18, "Nos", 12500, 17500),
        P("Home Inverter 900VA Sine Wave", "85044090", 18, 18, "Nos", 5500, 8500),
        P("Electric Water Heater 15L", "85161000", 18, 18, "Nos", 6500, 11000),
        P("Voltage Stabilizer 4kVA", "85044090", 18, 18, "Nos", 2400, 4200),
        P("Solar PV Module 540W Mono PERC", "85414300", 12, 5, "Nos", 11000, 16000),
        P("Solar Water Heater 200 LPD", "84191200", 12, 5, "Nos", 18000, 32000),
    ],
    "textiles": [
        P("Cotton Shirting Fabric 60s", "52083190", 5, 5, "Mtr", 80, 250),
        P("Polyester Viscose Suiting Fabric", "55151190", 5, 5, "Mtr", 180, 450),
        P("Rayon Printed Fabric", "55161200", 5, 5, "Mtr", 70, 180),
        P("Denim Fabric 12 oz", "52094200", 5, 5, "Mtr", 150, 320),
        P("Kanjivaram Silk Saree", "50072010", 5, 5, "Pcs", 6000, 25000),
        P("Handloom Cotton Saree", "52084190", 5, 5, "Pcs", 600, 2200),
        P("Combed Cotton Yarn 40s", "52052400", 5, 5, "Kg", 260, 340),
        P("Polyester Filament Yarn 150 Denier", "54023300", 12, 5, "Kg", 120, 180),
        P("Viscose Spun Yarn 30s", "55101110", 12, 5, "Kg", 200, 280),
        P("Double Bedsheet with 2 Pillow Covers", "63023100", "TEXTILE", "TEXTILE", "Set", 499, 3200),
        P("Cotton Bath Towel", "63026010", "TEXTILE", "TEXTILE", "Pcs", 199, 1200),
        P("Polyester Door Curtain 7 ft", "63039290", "TEXTILE", "TEXTILE", "Pcs", 299, 1500),
        P("Mink Blanket Double Bed", "63014000", "TEXTILE", "TEXTILE", "Pcs", 1200, 4500),
        P("Cotton Dohar Single", "63049260", "TEXTILE", "TEXTILE", "Pcs", 450, 1600),
    ],
    "apparel": [
        P("Men's Cotton Formal Shirt", "62052000", "TEXTILE", "TEXTILE", "Pcs", 499, 2999),
        P("Men's Slim Fit Denim Jeans", "62034200", "TEXTILE", "TEXTILE", "Pcs", 899, 3499),
        P("Women's Printed Cotton Kurti", "62044290", "TEXTILE", "TEXTILE", "Pcs", 399, 1999),
        P("Women's Anarkali Suit Set", "62044390", "TEXTILE", "TEXTILE", "Set", 1500, 5500),
        P("Kids Round Neck T-Shirt (Pack of 3)", "61091000", "TEXTILE", "TEXTILE", "Pkt", 299, 899),
        P("Men's Polo T-Shirt", "61051000", "TEXTILE", "TEXTILE", "Pcs", 399, 1499),
        P("Men's Wool Blend Blazer", "62033300", "TEXTILE", "TEXTILE", "Pcs", 2999, 7999),
        P("Unisex Track Pants", "61034300", "TEXTILE", "TEXTILE", "Pcs", 499, 1299),
        P("Women's Woollen Cardigan", "61101100", "TEXTILE", "TEXTILE", "Pcs", 699, 2999),
        P("School Uniform Shirt", "62052000", "TEXTILE", "TEXTILE", "Pcs", 250, 600),
        P("Men's Formal Leather Shoes", "64035190", "FOOTWEAR", "FOOTWEAR", "Pair", 999, 4999),
        P("Sports Running Shoes", "64041100", "FOOTWEAR", "FOOTWEAR", "Pair", 799, 4499),
        P("Women's Flat Sandals", "64029990", "FOOTWEAR", "FOOTWEAR", "Pair", 299, 1499),
        P("Rubber Flip Flops", "64022090", "FOOTWEAR", "FOOTWEAR", "Pair", 99, 299),
        P("School Shoes Black", "64039990", "FOOTWEAR", "FOOTWEAR", "Pair", 450, 1100),
    ],
    "groceries": [
        P("Basmati Rice (loose)", "10063020", 0, 0, "Kg", 60, 140),
        P("Sona Masoori Rice 25kg (packed)", "10063090", 5, 5, "Bag", 1200, 1800),
        P("Fresh Milk (loose)", "04012000", 0, 0, "Ltr", 50, 66),
        P("UHT Toned Milk 1L Tetra Pack", "04012000", 5, 0, "Nos", 66, 78),
        P("Paneer 200g (packed)", "04061000", 5, 0, "Pkt", 85, 110),
        P("Packed Wheat Atta 10kg", "11010000", 5, 5, "Bag", 380, 500),
        P("Toor Dal 1kg (packed)", "07136000", 5, 5, "Pkt", 120, 180),
        P("Sugar", "17019990", 5, 5, "Kg", 40, 48),
        P("Iodised Salt 1kg", "25010020", 0, 0, "Pkt", 22, 30),
        P("Kachi Ghani Mustard Oil 1L", "15149920", 5, 5, "Btl", 150, 190),
        P("Refined Sunflower Oil 1L", "15121910", 5, 5, "Pouch", 130, 170),
        P("Cow Ghee 1L", "04059020", 12, 5, "Ltr", 550, 700),
        P("Table Butter 500g", "04051000", 12, 5, "Pkt", 260, 290),
        P("Packed Tea 1kg", "09024020", 5, 5, "Pkt", 300, 600),
        P("Instant Coffee 200g Jar", "21011110", 18, 5, "Jar", 450, 750),
        P("Turmeric Powder 200g", "09103030", 5, 5, "Pkt", 45, 80),
        P("California Almonds 500g", "08021200", 12, 5, "Pkt", 420, 650),
        P("Cashew Nuts W320 500g", "08013220", 5, 5, "Pkt", 450, 650),
    ],
    "packaged_food": [
        P("Cream Biscuits Family Pack", "19053100", 18, 5, "Pkt", 30, 120),
        P("Aloo Bhujia Namkeen 400g", "21069099", 12, 5, "Pkt", 90, 130),
        P("Milk Chocolate Bar 50g", "18063200", 18, 5, "Nos", 40, 60),
        P("Instant Noodles (Pack of 4)", "19023010", 12, 5, "Pkt", 56, 72),
        P("Tomato Ketchup 1kg", "21032000", 12, 5, "Btl", 130, 170),
        P("Mixed Fruit Jam 500g", "20079910", 12, 5, "Jar", 140, 190),
        P("Corn Flakes 875g", "19041010", 18, 5, "Box", 320, 420),
        P("Vanilla Ice Cream Tub 1L", "21050000", 18, 5, "Nos", 180, 280),
        P("Packaged Drinking Water 20L Jar", "22011010", 12, 5, "Jar", 60, 110),
        P("Mixed Fruit Juice 1L", "20099000", 12, 5, "Nos", 99, 130),
        P("Aerated Soft Drink 2L", "22021010", 28, 40, "Btl", 90, 110, cess_old=12),
        P("Energy Drink 250ml Can", "22029990", 28, 40, "Can", 99, 125, cess_old=12),
        P("Malt Health Drink 500g", "19019090", 18, 5, "Jar", 230, 320),
        P("White Bread 400g", "19059010", 0, 0, "Pkt", 35, 50),
        P("Methi Khakhra 200g", "19059090", 5, 0, "Pkt", 60, 90),
        P("Pasta Penne 500g", "19021900", 12, 5, "Pkt", 90, 140),
    ],
    "personal_care": [
        P("Toilet Soap 100g (Pack of 4)", "34011190", 18, 5, "Pkt", 140, 220),
        P("Anti-Dandruff Shampoo 340ml", "33051090", 18, 5, "Btl", 280, 420),
        P("Coconut Hair Oil 500ml", "33059011", 18, 5, "Btl", 180, 260),
        P("Fluoride Toothpaste 150g", "33061020", 18, 5, "Nos", 90, 140),
        P("Toothbrush Soft (Pack of 4)", "96032100", 18, 5, "Pkt", 90, 180),
        P("Shaving Cream 70g", "33071010", 18, 5, "Nos", 60, 110),
        P("Talcum Powder 300g", "33049120", 18, 5, "Nos", 140, 230),
        P("Face Wash 100ml", "33049990", 18, 18, "Nos", 150, 350),
        P("Moisturising Body Lotion 400ml", "33049990", 18, 18, "Btl", 250, 450),
        P("Sanitary Napkins XL (Pack of 30)", "96190010", 0, 0, "Pkt", 280, 380),
        P("Baby Diapers Medium (Pack of 56)", "96190090", 12, 5, "Pkt", 650, 1100),
        P("Detergent Powder 1kg", "34022010", 18, 18, "Pkt", 90, 140),
        P("Dishwash Liquid 750ml", "34022090", 18, 18, "Btl", 150, 210),
        P("Eau de Parfum 100ml", "33030040", 18, 18, "Btl", 600, 2500),
        P("Hand Sanitizer 500ml", "38089400", 18, 18, "Btl", 180, 280),
    ],
    "stationery": [
        P("Ball Pen Blue (Pack of 10)", "96081019", 18, 18, "Pkt", 50, 120),
        P("Gel Pen Black (Pack of 5)", "96081019", 18, 18, "Pkt", 50, 100),
        P("Exercise Notebook 200 pages", "48202000", 12, 0, "Nos", 30, 80),
        P("Graph Book A4", "48202000", 12, 0, "Nos", 40, 90),
        P("A4 Copier Paper 75 GSM", "48025690", 12, 18, "Ream", 230, 320),
        P("HB Pencils (Box of 10)", "96091000", 12, 0, "Box", 40, 80),
        P("Erasers (Pack of 20)", "40169200", 5, 0, "Pkt", 60, 100),
        P("Pencil Sharpeners (Pack of 20)", "82141010", 12, 0, "Pkt", 60, 120),
        P("Wax Crayons 24 Shades", "96099090", 12, 0, "Box", 40, 120),
        P("Stapler No. 10", "84729020", 18, 18, "Nos", 60, 180),
        P("Box File Foolscap", "48203000", 18, 18, "Nos", 60, 150),
        P("Whiteboard Marker (Set of 4)", "96082000", 18, 18, "Set", 90, 180),
        P("Sticky Notes 3x3 (Pack of 5)", "48209090", 18, 18, "Pkt", 90, 200),
        P("Glue Stick 15g", "35069190", 18, 18, "Nos", 25, 60),
        P("Brown Envelopes 10x12 (Pack of 50)", "48171000", 18, 18, "Pkt", 120, 260),
        P("Printed Textbook", "49011010", 0, 0, "Nos", 150, 650),
    ],
    "pharma_medical": [
        P("Paracetamol 650mg Tablets (Strip of 15)", "30049099", 12, 5, "Strip", 28, 40),
        P("Cough Syrup 100ml", "30049011", 12, 5, "Btl", 95, 150),
        P("Amoxicillin 500mg Capsules (Strip of 10)", "30041010", 12, 5, "Strip", 70, 120),
        P("Digital Thermometer", "90251990", 18, 5, "Nos", 150, 350),
        P("Glucometer with 25 Test Strips", "90278990", 12, 5, "Kit", 900, 1800),
        P("Digital BP Monitor", "90189011", 12, 5, "Nos", 1400, 2800),
        P("Surgical Gloves (Box of 100)", "40151100", 12, 5, "Box", 450, 800),
        P("Crepe Bandage 10cm", "30059040", 12, 5, "Roll", 70, 140),
        P("Spectacle Frame Metal", "90031100", 12, 5, "Nos", 600, 3500),
        P("Single Vision Spectacle Lenses (Pair)", "90015000", 12, 5, "Pair", 800, 3000),
        P("Pulse Oximeter", "90181990", 12, 5, "Nos", 900, 1800),
        P("Hot Water Bag Rubber", "40149010", 18, 18, "Nos", 180, 350),
    ],
    "home_kitchen": [
        P("Stainless Steel Dinner Set 24 pcs", "73239310", 12, 5, "Set", 1500, 3500),
        P("Steel Water Bottle 1L", "73239390", 12, 5, "Nos", 250, 600),
        P("Aluminium Pressure Cooker 5L", "76151030", 12, 5, "Nos", 1200, 2400),
        P("Non-Stick Tawa 28cm", "76151030", 12, 5, "Nos", 450, 1100),
        P("Steel Kitchen Gas Stove 2 Burner", "73211110", 18, 18, "Nos", 2200, 4800),
        P("Plastic Bucket 20L", "39249090", 18, 18, "Nos", 150, 350),
        P("Wall Clock Analog", "91052100", 18, 18, "Nos", 350, 1200),
        P("Ergonomic Office Chair", "94013000", 18, 18, "Nos", 4500, 12000),
        P("Steel Almirah 4 Door", "94031090", 18, 18, "Nos", 11000, 19000),
        P("Sheesham Wood Dining Table 6 Seater", "94036000", 18, 18, "Nos", 18000, 42000),
        P("Foam Mattress Queen 6 inch", "94042100", 18, 18, "Nos", 8000, 18000),
        P("Bamboo Furniture Chair", "94038200", 12, 5, "Nos", 1500, 4500),
        P("Umbrella 3 Fold", "66019100", 12, 5, "Nos", 250, 650),
        P("Wax Candles (Pack of 12)", "34060010", 12, 5, "Pkt", 60, 150),
        P("Safety Matches (Pack of 10)", "36050010", 12, 5, "Pkt", 10, 25),
        P("Glass Tumbler Set of 6", "70133700", 18, 18, "Set", 180, 450),
    ],
    "automotive": [
        P("Car Tyre 185/65 R15 Tubeless", "40111010", 28, 18, "Nos", 4500, 7500),
        P("Two Wheeler Tyre 90/90-17", "40114010", 28, 18, "Nos", 1600, 2600),
        P("Car Battery 35Ah", "85071000", 28, 18, "Nos", 4500, 6500),
        P("Engine Oil 20W-40 1L", "27101980", 18, 18, "Ltr", 320, 520),
        P("Front Brake Pads Set", "87083000", 28, 18, "Set", 900, 2800),
        P("Clutch Plate Assembly", "87089300", 28, 18, "Nos", 2500, 6500),
        P("Spark Plug", "85111000", 28, 18, "Nos", 120, 450),
        P("Air Filter Element", "84213100", 18, 18, "Nos", 250, 900),
        P("ISI Full Face Helmet", "65061010", 18, 18, "Nos", 1100, 3500),
        P("Bicycle 26 inch Single Speed", "87120010", 12, 5, "Nos", 5500, 9500),
        P("Bicycle Tyre 26 x 1.95", "40115000", 5, 5, "Nos", 300, 650),
    ],
    "agriculture": [
        P("Drip Irrigation Kit 1 Acre", "84248100", 12, 5, "Set", 22000, 45000),
        P("Knapsack Sprayer 16L", "84244100", 12, 5, "Nos", 1400, 3200),
        P("Urea Fertilizer 45kg", "31021000", 5, 5, "Bag", 242, 267),
        P("Hybrid Vegetable Seeds 10g", "12099190", 0, 0, "Pkt", 80, 450),
        P("Cattle Feed 50kg", "23099010", 0, 0, "Bag", 1100, 1600),
        P("Garden Spade with Handle", "82011000", 0, 0, "Nos", 250, 650),
        P("Tractor Rear Tyre 13.6-28", "40117000", 18, 5, "Nos", 14000, 22000),
        P("Monoblock Water Pump 1 HP", "84137010", 18, 18, "Nos", 4500, 8500),
        P("Bio Pesticide Neem Oil 1L", "38089199", 12, 5, "Btl", 350, 700),
        P("Power Tiller Rotavator Blade Set", "84329090", 12, 5, "Set", 2500, 6000),
    ],
    "services": [
        P("IT Consulting Services", "998313", 18, 18, "Hrs", 1500, 4000),
        P("Software Development Services", "998314", 18, 18, "Hrs", 1200, 3500),
        P("Annual Maintenance Contract - Computers", "998713", 18, 18, None, 8000, 40000),
        P("Goods Transport (GTA) Freight", "996511", 5, 5, None, 2000, 25000),
        P("Restaurant Service", "996331", 5, 5, None, 500, 6000),
        P("Hotel Room Accommodation", "996311", 12, 5, "Night", 1500, 7000),
        P("Legal Consultancy", "998212", 18, 18, None, 5000, 50000),
        P("Courier Service", "996812", 18, 18, None, 100, 1500),
        P("Statutory Audit Fees", "998221", 18, 18, None, 15000, 120000),
        P("Hair Salon Services", "999721", 18, 5, None, 500, 6000),
        P("Gym Membership (Monthly)", "999723", 18, 5, None, 1000, 3500),
        P("Security Guard Services", "998525", 18, 18, None, 18000, 60000),
        P("Housekeeping Services", "998533", 18, 18, None, 12000, 45000),
        P("Digital Advertising Services", "998366", 18, 18, None, 10000, 150000),
        P("Event Management Services", "998596", 18, 18, None, 25000, 300000),
        P("Commercial Office Rent", "997212", 18, 18, None, 25000, 250000),
        P("Individual Health Insurance Premium", "997133", 18, 0, None, 8000, 35000),
    ],
}
