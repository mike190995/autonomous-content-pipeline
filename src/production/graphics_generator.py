"""
Graphics & Lower-Third Generator for Vertical Short Video (1080x1920).
Generates transparent PNG overlays with clean typography, rounded pills,
drop shadows, and high-contrast color schemes.
Updated with safe glyphs and optimized vertical layout to prevent subtitle collision.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = Path("data/output/graphics")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_PATH = "C:/Windows/Fonts/arialbd.ttf"
FONT_REGULAR = "C:/Windows/Fonts/arial.ttf"

def get_font(size: int, bold: bool = True):
    try:
        return ImageFont.truetype(FONT_PATH if bold else FONT_REGULAR, size)
    except Exception:
        return ImageFont.load_default()

def create_top_hook_pill() -> Path:
    """Header banner overlay pinned near top of frame."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Coordinates for pill (center top)
    x1, y1, x2, y2 = 80, 140, 1000, 290
    
    # Shadow
    draw.rounded_rectangle([x1 + 4, y1 + 6, x2 + 4, y2 + 6], radius=24, fill=(0, 0, 0, 160))
    # Background
    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(15, 23, 42, 235), outline=(250, 204, 21, 255), width=4)
    
    f_title = get_font(42, bold=True)
    f_sub = get_font(26, bold=True)
    
    title_text = "THE $300/MO ISLAND AC TRAP"
    sub_text = "SOLAR DIRECT AC  •  ZERO BATTERIES NEEDED"
    
    draw.text((540, y1 + 45), title_text, fill=(255, 255, 255, 255), font=f_title, anchor="mm")
    draw.text((540, y1 + 105), sub_text, fill=(250, 204, 21, 255), font=f_sub, anchor="mm")
    
    out_path = OUTPUT_DIR / "overlay_top_hook.png"
    img.save(out_path, "PNG")
    return out_path

def create_card_rate_compare() -> Path:
    """Card comparing Caribbean utility rates vs US rates (Safe Y: 1100 - 1380)."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    x1, y1, x2, y2 = 90, 1100, 990, 1380
    draw.rounded_rectangle([x1 + 4, y1 + 6, x2 + 4, y2 + 6], radius=24, fill=(0, 0, 0, 160))
    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(15, 23, 42, 235), outline=(239, 68, 68, 255), width=3)
    
    f_header = get_font(32, bold=True)
    f_line = get_font(30, bold=True)
    f_small = get_font(24, bold=False)
    
    draw.text((540, y1 + 40), "ISLAND UTILITY REALITY", fill=(239, 68, 68, 255), font=f_header, anchor="mm")
    draw.line([x1 + 40, y1 + 75, x2 - 40, y1 + 75], fill=(71, 85, 105, 200), width=2)
    
    draw.text((140, y1 + 120), "• CARIBBEAN UTILITIES:", fill=(255, 255, 255, 255), font=f_line, anchor="lm")
    draw.text((940, y1 + 120), "$0.25 - $0.40 / kWh", fill=(250, 204, 21, 255), font=f_line, anchor="rm")
    
    draw.text((140, y1 + 180), "• US MAINLAND AVG:", fill=(148, 163, 184, 255), font=f_line, anchor="lm")
    draw.text((940, y1 + 180), "$0.14 / kWh", fill=(148, 163, 184, 255), font=f_line, anchor="rm")
    
    draw.text((540, y1 + 235), "* Fuel Surcharge accounts for over 60% of total bills", fill=(248, 113, 113, 255), font=f_small, anchor="mm")
    
    out_path = OUTPUT_DIR / "overlay_rate_compare.png"
    img.save(out_path, "PNG")
    return out_path

def create_card_weather_reality() -> Path:
    """Card highlighting the Caribbean weather reality (Safe Y: 1100 - 1360)."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    x1, y1, x2, y2 = 90, 1100, 990, 1360
    draw.rounded_rectangle([x1 + 4, y1 + 6, x2 + 4, y2 + 6], radius=24, fill=(0, 0, 0, 160))
    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(15, 23, 42, 235), outline=(250, 204, 21, 255), width=3)
    
    f_header = get_font(34, bold=True)
    f_line = get_font(32, bold=True)
    
    draw.text((540, y1 + 45), "CARIBBEAN CLIMATE REALITY", fill=(250, 204, 21, 255), font=f_header, anchor="mm")
    draw.line([x1 + 40, y1 + 80, x2 - 40, y1 + 80], fill=(71, 85, 105, 200), width=2)
    
    draw.text((540, y1 + 135), "WEATHER #1:  HOT SUN", fill=(255, 255, 255, 255), font=f_line, anchor="mm")
    draw.text((540, y1 + 195), "WEATHER #2:  RAIN IN HOT SUN", fill=(56, 189, 248, 255), font=f_line, anchor="mm")
    
    out_path = OUTPUT_DIR / "overlay_weather_reality.png"
    img.save(out_path, "PNG")
    return out_path

def create_card_solar_direct() -> Path:
    """Card displaying the 3-4 panels direct to AC specs (Safe Y: 1100 - 1390)."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    x1, y1, x2, y2 = 90, 1100, 990, 1390
    draw.rounded_rectangle([x1 + 4, y1 + 6, x2 + 4, y2 + 6], radius=24, fill=(0, 0, 0, 160))
    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(15, 23, 42, 235), outline=(34, 197, 94, 255), width=3)
    
    f_header = get_font(32, bold=True)
    f_item = get_font(28, bold=True)
    
    draw.text((540, y1 + 40), "HYBRID DC MINI-SPLIT SYSTEM", fill=(34, 197, 94, 255), font=f_header, anchor="mm")
    draw.line([x1 + 40, y1 + 75, x2 - 40, y1 + 75], fill=(71, 85, 105, 200), width=2)
    
    draw.text((140, y1 + 120), "•  3 to 4 Solar Panels Direct to AC", fill=(255, 255, 255, 255), font=f_item, anchor="lm")
    draw.text((140, y1 + 175), "•  Zero Batteries  •  Zero Inverter", fill=(250, 204, 21, 255), font=f_item, anchor="lm")
    draw.text((140, y1 + 230), "•  Free Daytime Cooling from Hot Sun", fill=(34, 197, 94, 255), font=f_item, anchor="lm")
    
    out_path = OUTPUT_DIR / "overlay_solar_direct.png"
    img.save(out_path, "PNG")
    return out_path

def create_card_grid_secret() -> Path:
    """Card displaying zero backfeed, no utility permission, payback (Safe Y: 1100 - 1390)."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    x1, y1, x2, y2 = 90, 1100, 990, 1390
    draw.rounded_rectangle([x1 + 4, y1 + 6, x2 + 4, y2 + 6], radius=24, fill=(0, 0, 0, 160))
    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(15, 23, 42, 235), outline=(56, 189, 248, 255), width=3)
    
    f_header = get_font(32, bold=True)
    f_item = get_font(28, bold=True)
    
    draw.text((540, y1 + 40), "ZERO GRID INSTABILITY / BACKFEED", fill=(56, 189, 248, 255), font=f_header, anchor="mm")
    draw.line([x1 + 40, y1 + 75, x2 - 40, y1 + 75], fill=(71, 85, 105, 200), width=2)
    
    draw.text((140, y1 + 120), "•  No Utility Backfeed or Net-Metering", fill=(255, 255, 255, 255), font=f_item, anchor="lm")
    draw.text((140, y1 + 175), "•  No Approval Needed from T&TEC / Regulators", fill=(255, 255, 255, 255), font=f_item, anchor="lm")
    draw.text((140, y1 + 230), "•  Full Payback ROI in 1.5 - 2 Years", fill=(250, 204, 21, 255), font=f_item, anchor="lm")
    
    out_path = OUTPUT_DIR / "overlay_grid_secret.png"
    img.save(out_path, "PNG")
    return out_path

def create_card_cta() -> Path:
    """Call to Action pill for DM and follow (Safe Y: 1100 - 1380)."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    x1, y1, x2, y2 = 90, 1100, 990, 1380
    draw.rounded_rectangle([x1 + 4, y1 + 6, x2 + 4, y2 + 6], radius=24, fill=(0, 0, 0, 160))
    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(15, 23, 42, 235), outline=(250, 204, 21, 255), width=3)
    
    f_header = get_font(34, bold=True)
    f_line = get_font(28, bold=True)
    f_cta = get_font(30, bold=True)
    
    draw.text((540, y1 + 45), "WHAT'S YOUR CURRENT ELECTRIC BILL?", fill=(250, 204, 21, 255), font=f_header, anchor="mm")
    draw.line([x1 + 40, y1 + 80, x2 - 40, y1 + 80], fill=(71, 85, 105, 200), width=2)
    
    draw.text((540, y1 + 130), "Send me a DM with your bill", fill=(255, 255, 255, 255), font=f_line, anchor="mm")
    draw.text((540, y1 + 175), "I'll calculate your exact Solar AC Payback!", fill=(56, 189, 248, 255), font=f_line, anchor="mm")
    draw.text((540, y1 + 225), "FOLLOW FOR THE COMPLETE DIY GUIDE", fill=(34, 197, 94, 255), font=f_cta, anchor="mm")
    
    out_path = OUTPUT_DIR / "overlay_cta.png"
    img.save(out_path, "PNG")
    return out_path

def generate_all_overlays():
    print("Generating updated transparent lower-third and title overlays...")
    p1 = create_top_hook_pill()
    p2 = create_card_rate_compare()
    p3 = create_card_weather_reality()
    p4 = create_card_solar_direct()
    p5 = create_card_grid_secret()
    p6 = create_card_cta()
    print(f"Generated 6 overlays in {OUTPUT_DIR}")
    return [p1, p2, p3, p4, p5, p6]

if __name__ == "__main__":
    generate_all_overlays()
