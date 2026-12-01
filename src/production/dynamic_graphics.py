"""
Dynamic High-Retention Graphics Generator (Phase 3).
Creates television-grade glassmorphic visuals, split-screen assets, and tactile badges:
1. card_hook_pill.png: Floating dark glass header pill for opening hook.
2. split_rates.png (1080x960): Fuel surcharge dominance and island utility rate arbitrage.
3. split_hotsun.png (1080x960): Caribbean Weather #1 (Hot Sun & Peak Solar).
4. split_rain.png (1080x960): Caribbean Weather #2 (Rain in Hot Sun & 100% Humidity).
5. split_schematic.png (1080x960): Direct DC Mini-Split wiring with [NO BATTERIES NEEDED] stamp.
6. split_autonomy.png (1080x960): Zero Grid Backfeed & Legal Island Autonomy.
7. card_cta.png: Sleek DM & Follow prompt pill.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUTPUT_DIR = Path("data/output/graphics/dynamic")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"
FONT_REG = "C:/Windows/Fonts/arial.ttf"


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)
    except Exception:
        return ImageFont.load_default()


def create_hook_pill() -> Path:
    """Floating modern glass header pill with yellow badge (1080x1920 overlay canvas)."""
    out_path = OUTPUT_DIR / "card_hook_pill.png"
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Upper header pill at Y: 140 to 260
    pill_box = [60, 140, 1020, 260]
    # Drop shadow
    shadow = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([64, 146, 1024, 266], radius=24, fill=(0, 0, 0, 160))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    img.paste(shadow, (0, 0), shadow)

    # Main dark glass body
    draw.rounded_rectangle(pill_box, radius=24, fill=(15, 23, 42, 235), outline=(245, 158, 11, 255), width=3)

    # Red warning pill tag inside
    draw.rounded_rectangle([80, 160, 310, 240], radius=12, fill=(220, 38, 38, 255))
    draw.text((195, 200), "THE $300/MO", fill=(255, 255, 255, 255), font=font(24, bold=True), anchor="mm")

    # Main Title Text
    draw.text((330, 185), "ISLAND A/C TRAP", fill=(254, 240, 138, 255), font=font(34, bold=True))
    draw.text((330, 222), "SOLAR DIRECT • ZERO BATTERIES", fill=(148, 163, 184, 255), font=font(20, bold=False))

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def create_split_rates() -> Path:
    """Top 50% (1080x960) visual: Island Utility Bill Anatomy."""
    out_path = OUTPUT_DIR / "split_rates.png"
    img = Image.new("RGBA", (1080, 960), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    # Dark background with subtle radial glow
    for y in range(960):
        ratio = y / 960.0
        r = int(15 + 18 * ratio)
        g = int(23 + 12 * ratio)
        b = int(42 + 25 * ratio)
        draw.line([(0, y), (1080, y)], fill=(r, g, b, 255))

    # Title Card
    draw.rounded_rectangle([60, 40, 1020, 125], radius=20, fill=(30, 41, 59, 240), outline=(239, 68, 68, 255), width=3)
    draw.text((540, 82), "THE CARIBBEAN ELECTRIC BILL TRAP", fill=(248, 113, 113, 255), font=font(38, bold=True), anchor="mm")

    # Rate comparison boxes
    # Left: US Mainland
    draw.rounded_rectangle([70, 155, 510, 380], radius=20, fill=(15, 23, 42, 230), outline=(100, 116, 139, 255), width=2)
    draw.text((290, 195), "US MAINLAND", fill=(148, 163, 184, 255), font=font(26, bold=False), anchor="mm")
    draw.text((290, 265), "$0.14", fill=(255, 255, 255, 255), font=font(52, bold=True), anchor="mm")
    draw.text((290, 335), "Per Kilowatt-Hour", fill=(100, 116, 139, 255), font=font(22, bold=False), anchor="mm")

    # Right: Caribbean
    draw.rounded_rectangle([570, 155, 1010, 380], radius=20, fill=(38, 18, 24, 240), outline=(239, 68, 68, 255), width=3)
    draw.text((790, 195), "CARIBBEAN ISLANDS", fill=(248, 113, 113, 255), font=font(26, bold=False), anchor="mm")
    draw.text((790, 265), "$0.25 - $0.40+", fill=(254, 202, 202, 255), font=font(52, bold=True), anchor="mm")
    draw.text((790, 335), "Nearly 3X More Expensive!", fill=(239, 68, 68, 255), font=font(24, bold=True), anchor="mm")

    # Fuel Surcharge Dominance Bar
    draw.text((70, 420), "WHERE DOES YOUR MONEY GO?", fill=(255, 255, 255, 255), font=font(32, bold=True))

    bx, by, bw, bh = 70, 475, 940, 95
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=18, fill=(51, 65, 85, 255))
    fuel_w = int(bw * 0.62)
    draw.rounded_rectangle([bx, by, bx + fuel_w, by + bh], radius=18, fill=(220, 38, 38, 255))
    draw.text((bx + fuel_w // 2, by + bh // 2), "60% FUEL SURCHARGE (DIESEL)", fill=(255, 255, 255, 255), font=font(32, bold=True), anchor="mm")
    draw.text((bx + fuel_w + (bw - fuel_w) // 2, by + bh // 2), "40% BASE", fill=(203, 213, 225, 255), font=font(26, bold=False), anchor="mm")

    # Bottom Callout Box
    draw.rounded_rectangle([70, 615, 1010, 900], radius=24, fill=(15, 23, 42, 240), outline=(245, 158, 11, 255), width=3)
    draw.text((540, 675), "70% OF YOUR BILL IS JUST ONE MACHINE: A/C!", fill=(254, 240, 138, 255), font=font(34, bold=True), anchor="mm")
    draw.text((540, 750), "• Cut the A/C from the grid = Slash 60%+ off your bill", fill=(255, 255, 255, 255), font=font(28, bold=False), anchor="mm")
    draw.text((540, 810), "• Direct DC Solar AC requires ZERO batteries", fill=(52, 211, 153, 255), font=font(28, bold=True), anchor="mm")
    draw.text((540, 860), "• No $25,000 whole-house system needed", fill=(148, 163, 184, 255), font=font(24, bold=False), anchor="mm")

    # Gold Accent Dividing Line
    draw.line([(0, 954), (1080, 954)], fill=(239, 68, 68, 255), width=10)

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def create_split_hotsun() -> Path:
    """Top 50% (1080x960) visual: Caribbean Weather #1 (Hot Sun & Solar)."""
    out_path = OUTPUT_DIR / "split_hotsun.png"
    img = Image.new("RGBA", (1080, 960), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    # Sky gradient: deep indigo to warm golden amber
    for y in range(960):
        t = y / 960.0
        r = int(15 + (245 - 15) * (t ** 1.6) * 0.45)
        g = int(23 + (158 - 23) * (t ** 1.6) * 0.45)
        b = int(42 + (11 - 42) * (t ** 1.6) * 0.25)
        draw.line([(0, y), (1080, y)], fill=(r, g, b, 255))

    # Sun corona and core
    sx, sy = 540, 270
    for rad in range(260, 80, -12):
        alpha = int(70 * (1.0 - (rad - 80) / 180.0))
        draw.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=(251, 191, 36, alpha))
    draw.ellipse([sx - 80, sy - 80, sx + 80, sy + 80], fill=(255, 251, 235, 255))

    # Rooftop structure in lower half
    draw.polygon([(0, 680), (1080, 580), (1080, 960), (0, 960)], fill=(30, 41, 59, 255))

    # 4 Monocrystalline Solar Panels
    panel_coords = [
        [(80, 680), (280, 660), (260, 840), (60, 860)],
        [(320, 655), (520, 635), (500, 815), (300, 835)],
        [(560, 630), (760, 610), (740, 790), (540, 810)],
        [(800, 605), (1000, 585), (980, 765), (780, 785)],
    ]
    for poly in panel_coords:
        draw.polygon(poly, fill=(24, 48, 115, 255), outline=(56, 189, 248, 255), width=3)
        p1, p2, p3, p4 = poly
        mid1 = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)
        mid2 = ((p4[0] + p3[0]) // 2, (p4[1] + p3[1]) // 2)
        draw.line([mid1, mid2], fill=(96, 165, 250, 180), width=2)

    # Top Badge: WEATHER #1: HOT SUN
    draw.rounded_rectangle([100, 50, 980, 150], radius=22, fill=(0, 0, 0, 220), outline=(245, 158, 11, 255), width=3)
    draw.text((540, 100), "WEATHER #1: HOT SUN", fill=(254, 240, 138, 255), font=font(44, bold=True), anchor="mm")

    # Stat callout pill
    draw.rounded_rectangle([180, 870, 900, 940], radius=16, fill=(15, 23, 42, 240), outline=(52, 211, 153, 255), width=2)
    draw.text((540, 905), "PEAK COOLING DEMAND = PEAK SOLAR PRODUCTION", fill=(110, 231, 183, 255), font=font(22, bold=True), anchor="mm")

    # Gold Accent Dividing Line
    draw.line([(0, 954), (1080, 954)], fill=(245, 158, 11, 255), width=10)

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def create_split_rain() -> Path:
    """Top 50% (1080x960) visual: Caribbean Weather #2 (Rain in Hot Sun)."""
    out_path = OUTPUT_DIR / "split_rain.png"
    img = Image.new("RGBA", (1080, 960), (10, 15, 30, 255))
    draw = ImageDraw.Draw(img)

    # Moody storm gradient
    for y in range(960):
        t = y / 960.0
        r = int(12 + 20 * t)
        g = int(20 + 35 * t)
        b = int(38 + 65 * t)
        draw.line([(0, y), (1080, y)], fill=(r, g, b, 255))

    # Sun glowing behind storm clouds (Hot Sun + Rain paradox)
    sx, sy = 800, 220
    draw.ellipse([sx - 160, sy - 160, sx + 160, sy + 160], fill=(245, 158, 11, 60))
    draw.ellipse([sx - 70, sy - 70, sx + 70, sy + 70], fill=(254, 240, 138, 170))

    # Dramatic storm clouds
    clouds = [(220, 280, 190), (420, 240, 230), (620, 270, 210), (780, 320, 170), (940, 290, 190)]
    for cx, cy, cr in clouds:
        draw.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(30, 41, 59, 220))

    # Galvanized Zinc Roof in lower half
    draw.polygon([(0, 640), (1080, 600), (1080, 960), (0, 960)], fill=(51, 65, 85, 255))
    for rx in range(0, 1080, 45):
        draw.line([(rx, 640 - int(rx * 0.037)), (rx - 30, 960)], fill=(71, 85, 105, 255), width=4)

    # Rain streaks
    import random
    random.seed(101)
    for _ in range(250):
        x1 = random.randint(0, 1080)
        y1 = random.randint(160, 900)
        l = random.randint(35, 80)
        x2 = x1 - int(l * 0.35)
        y2 = y1 + l
        alpha = random.randint(120, 230)
        draw.line([(x1, y1), (x2, y2)], fill=(186, 230, 253, alpha), width=2)

    # Top Badge: WEATHER #2: RAIN IN HOT SUN!
    draw.rounded_rectangle([100, 50, 980, 150], radius=22, fill=(0, 0, 0, 220), outline=(56, 189, 248, 255), width=3)
    draw.text((540, 100), "WEATHER #2: RAIN IN HOT SUN!", fill=(125, 211, 252, 255), font=font(42, bold=True), anchor="mm")

    # Stat callout pill
    draw.rounded_rectangle([180, 870, 900, 940], radius=16, fill=(15, 23, 42, 240), outline=(56, 189, 248, 255), width=2)
    draw.text((540, 905), "100% HUMIDITY + EXTREME HEAT = CONSTANT COOLING", fill=(186, 230, 253, 255), font=font(22, bold=True), anchor="mm")

    # Blue Accent Dividing Line
    draw.line([(0, 954), (1080, 954)], fill=(56, 189, 248, 255), width=10)

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def create_split_schematic() -> Path:
    """Top 50% (1080x960) visual: High-Tech Direct DC Solar AC Architecture."""
    out_path = OUTPUT_DIR / "split_schematic.png"
    img = Image.new("RGBA", (1080, 960), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    # Header Card
    draw.rounded_rectangle([70, 30, 1010, 115], radius=20, fill=(30, 41, 59, 240), outline=(52, 211, 153, 255), width=3)
    draw.text((540, 72), "THE DIRECT DC SOLAR A/C BLUEPRINT", fill=(110, 231, 183, 255), font=font(36, bold=True), anchor="mm")

    # Left: 3-4 Solar Panels Box
    draw.rounded_rectangle([60, 145, 430, 520], radius=20, fill=(24, 48, 115, 190), outline=(56, 189, 248, 255), width=3)
    draw.text((245, 190), "3 - 4 SOLAR PANELS", fill=(255, 255, 255, 255), font=font(30, bold=True), anchor="mm")
    draw.text((245, 230), "(Standard 400W–550W)", fill=(148, 163, 184, 255), font=font(20, bold=False), anchor="mm")

    for py in [270, 345, 420]:
        draw.rectangle([100, py, 390, py + 55], fill=(30, 41, 59, 255), outline=(96, 165, 250, 255), width=2)
        draw.line([(245, py), (245, py + 55)], fill=(96, 165, 250, 200), width=2)

    # Right: Hybrid DC Mini Split Box
    draw.rounded_rectangle([650, 145, 1020, 520], radius=20, fill=(15, 23, 42, 240), outline=(52, 211, 153, 255), width=3)
    draw.text((835, 190), "HYBRID DC MINI-SPLIT", fill=(110, 231, 183, 255), font=font(30, bold=True), anchor="mm")
    draw.text((835, 230), "Dual DC Solar & AC Grid Input", fill=(148, 163, 184, 255), font=font(20, bold=False), anchor="mm")

    # Condenser fan graphic
    fc = (835, 375)
    draw.ellipse([fc[0] - 85, fc[1] - 85, fc[0] + 85, fc[1] + 85], outline=(110, 231, 183, 255), width=3)
    draw.ellipse([fc[0] - 30, fc[1] - 30, fc[0] + 30, fc[1] + 30], fill=(52, 211, 153, 255))
    draw.line([(fc[0] - 75, fc[1]), (fc[0] + 75, fc[1])], fill=(110, 231, 183, 255), width=4)
    draw.line([(fc[0], fc[1] - 75), (fc[0], fc[1] + 75)], fill=(110, 231, 183, 255), width=4)

    # Connecting Glowing DC Arrow
    draw.line([(430, 335), (650, 335)], fill=(245, 158, 11, 255), width=10)
    draw.polygon([(650, 335), (615, 310), (615, 360)], fill=(245, 158, 11, 255))
    draw.text((540, 300), "DIRECT DC", fill=(254, 240, 138, 255), font=font(24, bold=True), anchor="mm")
    draw.text((540, 370), "(No Inverter Loss)", fill=(148, 163, 184, 255), font=font(18, bold=False), anchor="mm")

    # Stamped Myth-Bust Box
    draw.rounded_rectangle([60, 560, 1020, 890], radius=24, fill=(35, 12, 18, 240), outline=(239, 68, 68, 255), width=4)
    draw.text((540, 625), "NO BATTERY BANK REQUIRED!", fill=(239, 68, 68, 255), font=font(42, bold=True), anchor="mm")
    draw.text((540, 700), "• Saves $10,000 - $15,000 in lithium batteries", fill=(255, 255, 255, 255), font=font(28, bold=False), anchor="mm")
    draw.text((540, 760), "• Runs 100% directly off the panels during daytime peak", fill=(255, 255, 255, 255), font=font(28, bold=False), anchor="mm")
    draw.text((540, 825), "• Seamlessly blends grid power at night only if needed", fill=(110, 231, 183, 255), font=font(28, bold=True), anchor="mm")

    # Emerald Accent Dividing Line
    draw.line([(0, 954), (1080, 954)], fill=(52, 211, 153, 255), width=10)

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def create_split_autonomy() -> Path:
    """Top 50% (1080x960) visual: Zero Grid Backfeed & Island Utility Independence."""
    out_path = OUTPUT_DIR / "split_autonomy.png"
    img = Image.new("RGBA", (1080, 960), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    # Header Card
    draw.rounded_rectangle([70, 35, 1010, 125], radius=20, fill=(30, 41, 59, 240), outline=(56, 189, 248, 255), width=3)
    draw.text((540, 80), "ZERO GRID BACKFEED & FULL AUTONOMY", fill=(125, 211, 252, 255), font=font(36, bold=True), anchor="mm")

    # 3 Checkmark Cards
    cards = [
        ("NO PERMISSION FROM T&TEC", "Zero grid backfeed means no net-metering waitlist", (52, 211, 153, 255)),
        ("ZERO VOLTAGE INSTABILITY", "Direct DC never backfeeds or trips grid breakers", (56, 189, 248, 255)),
        ("1.5 TO 2 YEAR FULL PAYBACK", "Fastest ROI in residential renewable energy", (245, 158, 11, 255)),
    ]

    for idx, (title, sub, color) in enumerate(cards):
        cy = 160 + idx * 230
        draw.rounded_rectangle([70, cy, 1010, cy + 195], radius=22, fill=(15, 23, 42, 240), outline=color, width=3)
        # Bullet badge
        draw.rounded_rectangle([100, cy + 30, 200, cy + 85], radius=12, fill=color)
        draw.text((150, cy + 57), f"#{idx+1}", fill=(0, 0, 0, 255), font=font(28, bold=True), anchor="mm")
        # Text
        draw.text((230, cy + 45), title, fill=(255, 255, 255, 255), font=font(32, bold=True))
        draw.text((230, cy + 95), sub, fill=(148, 163, 184, 255), font=font(24, bold=False))

    # Cyan Accent Dividing Line
    draw.line([(0, 954), (1080, 954)], fill=(56, 189, 248, 255), width=10)

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def create_cta_pill() -> Path:
    """Floating CTA pill for outro (1080x1920 overlay canvas)."""
    out_path = OUTPUT_DIR / "card_cta.png"
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Box at Y: 1200 to 1420
    pill_box = [60, 1200, 1020, 1420]
    draw.rounded_rectangle(pill_box, radius=28, fill=(15, 23, 42, 245), outline=(52, 211, 153, 255), width=4)

    draw.text((540, 1255), "WHAT DOES YOUR ELECTRIC BILL LOOK LIKE?", fill=(254, 240, 138, 255), font=font(34, bold=True), anchor="mm")
    draw.text((540, 1315), "SEND ME A DM WITH YOUR BILL", fill=(255, 255, 255, 255), font=font(38, bold=True), anchor="mm")
    draw.text((540, 1375), "I'll calculate your exact payback time + follow for DIY guides!", fill=(110, 231, 183, 255), font=font(24, bold=False), anchor="mm")

    img.save(out_path)
    print(f"Generated: {out_path}")
    return out_path


def generate_all_dynamic_graphics():
    print("Generating complete dynamic graphic suite...")
    create_hook_pill()
    create_split_rates()
    create_split_hotsun()
    create_split_rain()
    create_split_schematic()
    create_split_autonomy()
    create_cta_pill()
    print("Complete dynamic graphics suite generated successfully!")


if __name__ == "__main__":
    generate_all_dynamic_graphics()
