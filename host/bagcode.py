"""Reads the square Data Matrix code on DigiKey and Mouser bags (ISO 15434 / ANSI MH10.8.2 fields)."""
import re

GS, RS, EOT = "\x1d", "\x1e", "\x04"
SHOWN = {"␝": GS, "␞": RS, "␄": EOT}        # how the scan box displays the separators


class BadCode(ValueError):
    pass


def is_bag_code(text):
    return "[)>" in text[:4]


def parse(text):
    """Bag code text to a dict: mpn, qty, vendor, vendor_pn, maker, order, lot, date_code, code."""
    for a, b in SHOWN.items():
        text = text.replace(a, b)
    text = text.strip(" \r\n")
    if not is_bag_code(text):
        raise BadCode("This is not a DigiKey or Mouser bag code.")
    body = text[text.index("[)>") + 3:].lstrip(RS)
    if body[:2] != "06":
        raise BadCode("This code uses a format this program does not know.")
    if GS not in body:
        raise BadCode("The scanner left out the separators, so the part number cannot be read reliably. "
                      "Turn on control characters (GS) in the scanner's settings.")
    f = {}
    for field in body[2:].split(GS):
        m = re.match(r"(\d{0,3}[A-Z])(.*)", field.strip(RS + EOT + "\r\n"), re.S)
        if m:
            f.setdefault(m[1], m[2].strip())
    mpn = f.get("1P", "")
    if not mpn:
        raise BadCode("This code has no manufacturer part number. Type the part number instead.")
    qty = f.get("Q", "")
    if "30P" in f or "12Z" in f or "20Z" in f:
        vendor, number = "DigiKey", f.get("30P") or f.get("P", "")
    elif "14K" in f:
        vendor, number = "Mouser", ""
    else:
        vendor, number = "", f.get("P", "")
    return {"mpn": mpn, "qty": int(qty) if qty.isdigit() else None, "vendor": vendor, "vendor_pn": number,
            "maker": f.get("1V", ""), "order": f.get("1K") or f.get("K", ""), "lot": f.get("1T", ""),
            "date_code": f.get("9D") or f.get("10D", ""), "code": text}


def decode_image(image):
    """Bag code text found in a PIL image, or None."""
    import zxingcpp
    image = image.convert("L")
    if max(image.size) > 2400:
        image.thumbnail((2400, 2400))
    found = [r.text for r in zxingcpp.read_barcodes(image)]
    found = [re.sub(r"<(GS|RS|EOT)>", lambda m: {"GS": GS, "RS": RS, "EOT": EOT}[m[1]], t) for t in found]
    return next((t for t in found if is_bag_code(t)), None)


def decode_file(path):
    from PIL import Image, ImageOps
    try:
        with Image.open(path) as im:
            text = decode_image(ImageOps.exif_transpose(im))
    except OSError as e:
        raise BadCode(f"The picture could not be opened: {e}") from None
    if not text:
        raise BadCode("No bag code found in this picture. Move closer, avoid glare and keep the whole square in view.")
    return text
