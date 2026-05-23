import os
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
from PIL import Image, ImageDraw, ImageFont
import io


def generate_qr_code(url: str, business_id: int, business_name: str,
                     color: str = '#000000', qr_dir: str = 'static/qr_codes') -> str:
    """
    Generate a styled QR code PNG for a business review URL.

    Args:
        url: The full review page URL to encode.
        business_id: Unique business ID (used in filename).
        business_name: Business name (used in label).
        color: Hex color for QR modules (default black).
        qr_dir: Directory to save QR images.

    Returns:
        Relative path to the saved QR code image.
    """
    os.makedirs(qr_dir, exist_ok=True)

    # --- Build QR code ---
    qr = qrcode.QRCode(
        version=3,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=3,
    )
    qr.add_data(url)
    qr.make(fit=True)

    # Convert hex color to RGB tuple
    try:
        hex_color = color.lstrip('#')
        fill_color = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        fill_color = (0, 0, 0)

    # Generate styled image with rounded modules
    try:
        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=RoundedModuleDrawer(),
            fill_color=fill_color,
            back_color=(255, 255, 255),
        )
        img = img.convert('RGBA')
    except Exception:
        # Fallback to basic QR if styled fails
        img = qr.make_image(fill_color=fill_color, back_color=(255, 255, 255))
        img = img.convert('RGBA')

    # --- Add label below QR ---
    qr_width, qr_height = img.size
    label_height = 50
    canvas_height = qr_height + label_height

    canvas = Image.new('RGBA', (qr_width, canvas_height), (255, 255, 255, 255))
    canvas.paste(img, (0, 0))

    draw = ImageDraw.Draw(canvas)

    # Draw label text
    label = f"⭐ Rate {business_name[:28]}"
    try:
        # Try to use a nicer font if available
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    # Center the text
    try:
        bbox = draw.textbbox((0, 0), label, font=font)
        text_width = bbox[2] - bbox[0]
    except Exception:
        text_width = len(label) * 8

    x = (qr_width - text_width) // 2
    y = qr_height + 10
    draw.text((x, y), label, fill=(50, 50, 50, 255), font=font)

    # --- Save ---
    filename = f"qr_business_{business_id}.png"
    filepath = os.path.join(qr_dir, filename)
    canvas.save(filepath, 'PNG')

    return f"qr_codes/{filename}"


def regenerate_qr(business, base_url: str, qr_dir: str) -> str:
    """Convenience wrapper — regenerate QR for an existing business object."""
    review_url = f"{base_url}/review/{business.id}"
    return generate_qr_code(
        url=review_url,
        business_id=business.id,
        business_name=business.business_name,
        color=business.qr_color or '#000000',
        qr_dir=qr_dir,
    )
