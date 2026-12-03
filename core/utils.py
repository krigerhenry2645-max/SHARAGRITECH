import re


def normalize_phone(raw):
    """0712345678 / +254712345678 / 254712345678 all become 254712345678.
    Returns None if it is not a valid Safaricom-style number."""
    phone = re.sub(r"[\s\-+]", "", str(raw or ""))
    if phone.startswith("0"):
        phone = "254" + phone[1:]
    return phone if re.fullmatch(r"254[17]\d{8}", phone) else None