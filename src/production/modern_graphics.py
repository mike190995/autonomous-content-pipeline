"""
Modern Obsidian Glassmorphic Graphics Engine (Phase 3 - Refined).
Generates high-end, minimalist 1080x1920 graphic cards with a deep obsidian / frosted glass
aesthetic, electric cyan (#00F2FE) and emerald (#10B981) highlights, clean typography,
and crisp vector shapes (no missing font glyphs or text overflow).

Specifically calibrated for Face-in-a-Bubble PiP:
All cards layout their visual diagrams and metrics within Y: 80 to 1160,
guaranteeing zero visual overlap with the 400x400 circular creator bubble (X: 630, Y: 1220)
and bottom kinetic subtitles (Y: 1700).
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUTPUT_DIR = Path("data/output/graphics/obsidian")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WIDTH, HEIGHT = 1080, 1920

# Modern Art-Directed Palette
OBSIDIAN_BG = (10, 14, 26, 255)         # #0A0E1A
CARD_BG = (18, 24, 42, 230)             # Sleek frosted slate
CARD_BORDER = (38, 50, 78, 255)         # 1px crisp glass rim
CYAN_ACCENT = (0, 242, 254, 255)        # Electric Cyan #00F2FE
EMERALD_ACCENT = (16, 185, 129, 255)    # Emerald Green #10B981
AMBER_ACCENT = (245, 158, 11, 255)      # Amber Orange #F59E0B
RED_ACCENT = (239, 68, 68, 255)         # Coral Red #EF4444
TEXT_WHITE = (248, 250, 252, 255)       # High-contrast white
TEXT_MUTED = (148, 163, 184, 255)       # Secondary silver-slate
TEXT_DIM = (100, 116, 139, 255)         # Tertiary slate


def get_fonts():
    """Load system TTF fonts with graceful fallbacks."""
    font_bold_candidates = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
    ]
    font_reg_candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]

    huge_font = None
    title_font = None
    sub_font = None
    body_font = None
    small_font = None
    badge_font = None

    for f in font_bold_candidates:
        if Path(f).exists():
            huge_font = ImageFont.truetype(f, 56)
            title_font = ImageFont.truetype(f, 36)
            sub_font = ImageFont.truetype(f, 28)
            badge_font = ImageFont.truetype(f, 24)
            break

    for f in font_reg_candidates:
        if Path(f).exists():
            body_font = ImageFont.truetype(f, 24)
            small_font = ImageFont.truetype(f, 20)
            break

    if not title_font:
        huge_font = ImageFont.load_default()
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()
        badge_font = ImageFont.load_default()
        body_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    return huge_font, title_font, sub_font, badge_font, body_font, small_font


HUGE_FONT, TITLE_FONT, SUB_FONT, BADGE_FONT, BODY_FONT, SMALL_FONT = get_fonts()


def draw_rounded_card(draw, box, radius=20, fill=CARD_BG, outline=CARD_BORDER, width=2):
    """Draws a clean glassmorphic rounded rectangle with border."""
    x0, y0, x1, y1 = box
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=outline, width=width)


def draw_vector_check(draw, cx, cy, radius=18, bg=EMERALD_ACCENT):
    """Draws a clean vector checkmark icon."""
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=bg)
    # Checkmark points: left, bottom elbow, top right
    p1 = (cx - 7, cy)
    p2 = (cx - 2, cy + 6)
    p3 = (cx + 8, cy - 6)
    draw.line([p1, p2, p3], fill=OBSIDIAN_BG, width=3, joint="round")


def draw_vector_badge(draw, cx, cy, num_str, radius=20, bg=CYAN_ACCENT):
    """Draws a numbered circular badge."""
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=bg)
    bbox = draw.textbbox((0, 0), num_str, font=BADGE_FONT)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw // 2, cy - th // 2 - 2), num_str, font=BADGE_FONT, fill=OBSIDIAN_BG)


def create_base_canvas():
    """Creates a 1080x1920 base canvas with subtle radial illumination."""
    base = Image.new("RGBA", (WIDTH, HEIGHT), OBSIDIAN_BG)
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.ellipse([WIDTH // 2 - 350, -100, WIDTH // 2 + 350, 450], fill=(0, 242, 254, 22))
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    base = Image.alpha_composite(base, glow)
    return base


def generate_card_rates() -> Path:
    """Card 1: Caribbean vs Mainland Electricity Rates & Fuel Surcharge."""
    im = create_base_canvas()
    draw = ImageDraw.Draw(im)

    # Header Card (Y: 90 - 210)
    draw_rounded_card(draw, [60, 90, WIDTH - 60, 210])
    draw.text((90, 112), "THE REAL COST OF ISLAND POWER", font=SMALL_FONT, fill=CYAN_ACCENT)
    draw.text((90, 142), "Why Your Electric Bill Is So High", font=TITLE_FONT, fill=TEXT_WHITE)

    # Comparison Grid (Y: 240 - 640)
    # Left Card: Mainland
    draw_rounded_card(draw, [60, 240, 520, 640])
    draw.text((90, 265), "MAINLAND US / EU", font=SMALL_FONT, fill=TEXT_MUTED)
    draw.text((90, 305), "$0.14", font=HUGE_FONT, fill=TEXT_WHITE)
    draw.text((90, 375), "per kilowatt-hour", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((90, 440), "• Modern high-voltage grid", font=SMALL_FONT, fill=TEXT_MUTED)
    draw.text((90, 475), "• Regulated stable pricing", font=SMALL_FONT, fill=TEXT_MUTED)
    draw.text((90, 510), "• Low base fuel costs", font=SMALL_FONT, fill=TEXT_MUTED)
    draw.ellipse([90, 580, 106, 596], fill=EMERALD_ACCENT)
    draw.text((120, 576), "Low Base Cost", font=SMALL_FONT, fill=EMERALD_ACCENT)

    # Right Card: Caribbean
    draw_rounded_card(draw, [560, 240, WIDTH - 60, 640], outline=RED_ACCENT)
    draw.text((590, 265), "CARIBBEAN ISLANDS", font=SMALL_FONT, fill=RED_ACCENT)
    draw.text((590, 305), "$0.40+", font=HUGE_FONT, fill=RED_ACCENT)
    draw.text((590, 375), "per kilowatt-hour", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((590, 440), "• 100% Imported Diesel", font=SMALL_FONT, fill=TEXT_WHITE)
    draw.text((590, 475), "• Fuel Surcharge: 60-70%", font=SMALL_FONT, fill=AMBER_ACCENT)
    draw.text((590, 510), "• Compounding peak rate", font=SMALL_FONT, fill=TEXT_WHITE)
    draw.ellipse([590, 580, 606, 596], fill=RED_ACCENT)
    draw.text((620, 576), "3X Surcharge Trap", font=SMALL_FONT, fill=RED_ACCENT)

    # Explainer Card (Y: 670 - 1050)
    draw_rounded_card(draw, [60, 670, WIDTH - 60, 1050])
    draw.text((90, 695), "BILL BREAKDOWN", font=SMALL_FONT, fill=CYAN_ACCENT)
    draw.text((90, 725), "Where Does That $300 - $400 Go?", font=TITLE_FONT, fill=TEXT_WHITE)

    # Bar 1: AC Compressor 70%
    draw.text((90, 785), "Air Conditioning (Compressor Load): 70%", font=BODY_FONT, fill=TEXT_WHITE)
    draw.rounded_rectangle([90, 825, WIDTH - 90, 860], radius=8, fill=(28, 38, 58, 255))
    draw.rounded_rectangle([90, 825, int(90 + (WIDTH - 180) * 0.70), 860], radius=8, fill=CYAN_ACCENT)

    # Bar 2: Everything Else 30%
    draw.text((90, 885), "Lights, Fridge, TV, Devices: 30%", font=BODY_FONT, fill=TEXT_MUTED)
    draw.rounded_rectangle([90, 925, WIDTH - 90, 960], radius=8, fill=(28, 38, 58, 255))
    draw.rounded_rectangle([90, 925, int(90 + (WIDTH - 180) * 0.30), 960], radius=8, fill=TEXT_MUTED)

    draw.text((90, 995), "Direct Solar Solution: Zero Battery Required", font=SUB_FONT, fill=EMERALD_ACCENT)

    out_path = OUTPUT_DIR / "card_rates_obsidian.png"
    im.save(out_path)
    print(f"[GRAPHIC] Generated {out_path.name}")
    return out_path


def generate_card_schematic() -> Path:
    """Card 2: Solar DC Direct Mini-Split Circuit Architecture."""
    im = create_base_canvas()
    draw = ImageDraw.Draw(im)

    # Header Card (Y: 90 - 210)
    draw_rounded_card(draw, [60, 90, WIDTH - 60, 210])
    draw.text((90, 112), "DIRECT DC SOLAR ARCHITECTURE", font=SMALL_FONT, fill=CYAN_ACCENT)
    draw.text((90, 142), "How Solar Direct AC Works (Zero Battery)", font=TITLE_FONT, fill=TEXT_WHITE)

    # Step 1: Solar Panels (Y: 240 - 420)
    draw_rounded_card(draw, [60, 240, WIDTH - 60, 420])
    draw_vector_badge(draw, 110, 290, "1", radius=22, bg=AMBER_ACCENT)
    draw.text((155, 275), "3 to 4 High-Efficiency Solar Panels", font=SUB_FONT, fill=TEXT_WHITE)
    draw.text((155, 320), "Generates 1,200W - 1,600W high-voltage DC power", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 360), "Direct solar energy — No $25,000 battery bank needed", font=SMALL_FONT, fill=EMERALD_ACCENT)

    # Arrow 1
    draw.text((WIDTH // 2 - 10, 432), "v", font=TITLE_FONT, fill=CYAN_ACCENT)

    # Step 2: DC Terminal Bus (Y: 470 - 650)
    draw_rounded_card(draw, [60, 470, WIDTH - 60, 650])
    draw_vector_badge(draw, 110, 520, "2", radius=22, bg=CYAN_ACCENT)
    draw.text((155, 505), "Direct MC4 Lines to Outdoor Condenser", font=SUB_FONT, fill=TEXT_WHITE)
    draw.text((155, 550), "Plugs straight into hybrid DC terminal bus", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 590), "Zero bulky inverters, zero complex utility wiring", font=SMALL_FONT, fill=CYAN_ACCENT)

    # Arrow 2
    draw.text((WIDTH // 2 - 10, 662), "v", font=TITLE_FONT, fill=CYAN_ACCENT)

    # Step 3: Inverter Compressor (Y: 700 - 880)
    draw_rounded_card(draw, [60, 700, WIDTH - 60, 880])
    draw_vector_badge(draw, 110, 750, "3", radius=22, bg=EMERALD_ACCENT)
    draw.text((155, 735), "Variable-Speed DC Inverter Compressor", font=SUB_FONT, fill=TEXT_WHITE)
    draw.text((155, 780), "Compressor speed matches solar intensity 1:1", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 820), "100% Free daytime cooling during peak sun hours", font=SMALL_FONT, fill=EMERALD_ACCENT)

    # Night-Time Fallback Card (Y: 920 - 1060)
    draw_rounded_card(draw, [60, 920, WIDTH - 60, 1060], fill=(16, 185, 129, 25), outline=EMERALD_ACCENT)
    draw.text((90, 945), "NIGHT-TIME AUTO FALLBACK", font=SMALL_FONT, fill=EMERALD_ACCENT)
    draw.text((90, 985), "Standard AC plug sips grid electricity only after sundown", font=BODY_FONT, fill=TEXT_WHITE)

    out_path = OUTPUT_DIR / "card_schematic_obsidian.png"
    im.save(out_path)
    print(f"[GRAPHIC] Generated {out_path.name}")
    return out_path


def generate_card_autonomy() -> Path:
    """Card 3: Utility Autonomy & Rapid Payback Checklist."""
    im = create_base_canvas()
    draw = ImageDraw.Draw(im)

    # Header Card (Y: 90 - 210)
    draw_rounded_card(draw, [60, 90, WIDTH - 60, 210])
    draw.text((90, 112), "REGULATORY & FINANCIAL AUTONOMY", font=SMALL_FONT, fill=EMERALD_ACCENT)
    draw.text((90, 142), "Why This Crushes Traditional Solar", font=TITLE_FONT, fill=TEXT_WHITE)

    # 4 Rows (Y: 240 - 1050)
    items = [
        ("ZERO GRID BACKFEED", "Cannot push power back to poles — zero legal red tape.", CYAN_ACCENT),
        ("NO UTILITY APPROVAL", "Skip T&TEC / JPS / LUMA 12-month inspection queues.", EMERALD_ACCENT),
        ("UNDER $1,800 HARDWARE", "Fraction of a $25,000 whole-home battery backup system.", AMBER_ACCENT),
        ("14 TO 18 MONTH ROI", "Electricity bill savings pay off the entire unit in under 2 years.", EMERALD_ACCENT),
    ]

    y_pos = 240
    for title, desc, accent in items:
        draw_rounded_card(draw, [60, y_pos, WIDTH - 60, y_pos + 180])
        draw_vector_check(draw, 110, y_pos + 55, radius=22, bg=accent)
        draw.text((160, y_pos + 38), title, font=SUB_FONT, fill=TEXT_WHITE)
        draw.text((160, y_pos + 85), desc, font=BODY_FONT, fill=TEXT_MUTED)
        y_pos += 210

    out_path = OUTPUT_DIR / "card_autonomy_obsidian.png"
    im.save(out_path)
    print(f"[GRAPHIC] Generated {out_path.name}")
    return out_path


def generate_card_weather() -> Path:
    """Card 4: Caribbean Weather Paradox (Hot Sun vs Rain in Hot Sun)."""
    im = create_base_canvas()
    draw = ImageDraw.Draw(im)

    # Header Card (Y: 90 - 210)
    draw_rounded_card(draw, [60, 90, WIDTH - 60, 210])
    draw.text((90, 112), "THE CARIBBEAN CLIMATE PARADOX", font=SMALL_FONT, fill=AMBER_ACCENT)
    draw.text((90, 142), "Two Types of Island Weather", font=TITLE_FONT, fill=TEXT_WHITE)

    # Weather 1: Blazing Hot Sun (Y: 240 - 560)
    draw_rounded_card(draw, [60, 240, WIDTH - 60, 560], outline=AMBER_ACCENT)
    draw_vector_badge(draw, 110, 290, "1", radius=22, bg=AMBER_ACCENT)
    draw.text((155, 275), "Weather #1: Blazing Hot Sun", font=SUB_FONT, fill=TEXT_WHITE)
    draw.text((155, 320), "Ambient temperatures reach 90°F - 95°F+ in direct midday sun", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 360), "AC thermal cooling load hits 100% maximum demand", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 410), "PERFECT MATCH: Solar panels produce maximum DC wattage at the exact same hour", font=SMALL_FONT, fill=EMERALD_ACCENT)
    draw.ellipse([155, 475, 171, 491], fill=EMERALD_ACCENT)
    draw.text((185, 471), "100% Free Solar Direct Cooling", font=SMALL_FONT, fill=EMERALD_ACCENT)

    # Weather 2: Rain in Hot Sun (Y: 590 - 920)
    draw_rounded_card(draw, [60, 590, WIDTH - 60, 920], outline=CYAN_ACCENT)
    draw_vector_badge(draw, 110, 640, "2", radius=22, bg=CYAN_ACCENT)
    draw.text((155, 625), "Weather #2: Rain in Hot Sun", font=SUB_FONT, fill=TEXT_WHITE)
    draw.text((155, 670), "Tropical downpours spike relative humidity to 90% - 100%", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 710), "Extreme latent moisture makes indoor spaces feel like saunas", font=BODY_FONT, fill=TEXT_MUTED)
    draw.text((155, 760), "HYBRID ADVANTAGE: System dehumidifies constantly with diffuse light & AC backup", font=SMALL_FONT, fill=CYAN_ACCENT)
    draw.ellipse([155, 825, 171, 841], fill=CYAN_ACCENT)
    draw.text((185, 821), "Continuous Island Comfort & Dehumidification", font=SMALL_FONT, fill=CYAN_ACCENT)

    out_path = OUTPUT_DIR / "card_weather_obsidian.png"
    im.save(out_path)
    print(f"[GRAPHIC] Generated {out_path.name}")
    return out_path


def create_obsidian_hook_pill() -> Path:
    """Floating modern obsidian glass header pill (1080x1920 overlay canvas)."""
    out_path = OUTPUT_DIR / "card_hook_pill.png"
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Upper header pill at Y: 130 to 250
    # Drop shadow
    shadow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([64, 136, 1024, 256], radius=24, fill=(0, 0, 0, 180))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    img.paste(shadow, (0, 0), shadow)

    # Main dark obsidian glass body
    draw.rounded_rectangle([60, 130, 1020, 250], radius=24, fill=(12, 18, 32, 240), outline=CYAN_ACCENT, width=2)

    # Coral red tag badge inside
    draw.rounded_rectangle([80, 150, 320, 230], radius=14, fill=(239, 68, 68, 240))
    draw.text((200, 190), "THE $400/MO", fill=TEXT_WHITE, font=BADGE_FONT, anchor="mm")

    # Main Title Text
    draw.text((345, 172), "ISLAND A/C TRAP", fill=TEXT_WHITE, font=TITLE_FONT, anchor="lm")
    draw.text((345, 212), "RUN DIRECT ON SOLAR • ZERO BATTERY BANK", fill=CYAN_ACCENT, font=SMALL_FONT, anchor="lm")

    img.save(out_path)
    print(f"[GRAPHIC] Generated {out_path.name}")
    return out_path


def create_obsidian_cta_pill() -> Path:
    """Floating modern obsidian glass CTA pill for outro (1080x1920 overlay canvas)."""
    out_path = OUTPUT_DIR / "card_cta.png"
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Lower CTA pill at Y: 1400 to 1540 (just above subtitles)
    shadow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([74, 1406, 1014, 1546], radius=24, fill=(0, 0, 0, 180))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    img.paste(shadow, (0, 0), shadow)

    draw.rounded_rectangle([70, 1400, 1010, 1540], radius=24, fill=(12, 18, 32, 240), outline=EMERALD_ACCENT, width=2)
    draw_vector_check(draw, 130, 1470, radius=24, bg=EMERALD_ACCENT)
    draw.text((180, 1450), "DROP YOUR BILL & ISLAND BELOW", fill=TEXT_WHITE, font=TITLE_FONT, anchor="lm")
    draw.text((180, 1495), "I will calculate your exact Solar AC payback time", fill=TEXT_MUTED, font=BODY_FONT, anchor="lm")

    img.save(out_path)
    print(f"[GRAPHIC] Generated {out_path.name}")
    return out_path


def generate_all_obsidian_graphics():
    """Generates all modern obsidian graphics."""
    print("Generating Refined Modern Obsidian Glassmorphic Graphics...")
    p1 = generate_card_rates()
    p2 = generate_card_schematic()
    p3 = generate_card_autonomy()
    p4 = generate_card_weather()
    p5 = create_obsidian_hook_pill()
    p6 = create_obsidian_cta_pill()
    print("All Refined Obsidian Graphics Generated Successfully!")
    return [p1, p2, p3, p4, p5, p6]


if __name__ == "__main__":
    generate_all_obsidian_graphics()
