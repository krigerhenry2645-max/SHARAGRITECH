# Approximate county centres (latitude, longitude). We use these later for weather.
COUNTY_COORDS = {
    "Baringo": (0.47, 35.97), "Bomet": (-0.78, 35.34), "Bungoma": (0.57, 34.56),
    "Busia": (0.46, 34.11), "Elgeyo-Marakwet": (0.78, 35.51), "Embu": (-0.53, 37.46),
    "Garissa": (-0.45, 39.65), "Homa Bay": (-0.53, 34.46), "Isiolo": (0.35, 37.58),
    "Kajiado": (-1.85, 36.78), "Kakamega": (0.28, 34.75), "Kericho": (-0.37, 35.28),
    "Kiambu": (-1.17, 36.83), "Kilifi": (-3.63, 39.85), "Kirinyaga": (-0.50, 37.28),
    "Kisii": (-0.68, 34.77), "Kisumu": (-0.09, 34.77), "Kitui": (-1.37, 38.01),
    "Kwale": (-4.17, 39.45), "Laikipia": (0.36, 36.78), "Lamu": (-2.27, 40.90),
    "Machakos": (-1.52, 37.26), "Makueni": (-1.80, 37.62), "Mandera": (3.94, 41.86),
    "Marsabit": (2.33, 37.99), "Meru": (0.05, 37.65), "Migori": (-1.06, 34.47),
    "Mombasa": (-4.04, 39.67), "Murang'a": (-0.72, 37.15), "Nairobi": (-1.29, 36.82),
    "Nakuru": (-0.30, 36.07), "Nandi": (0.18, 35.12), "Narok": (-1.08, 35.87),
    "Nyamira": (-0.57, 34.95), "Nyandarua": (-0.40, 36.37), "Nyeri": (-0.42, 36.95),
    "Samburu": (1.10, 36.70), "Siaya": (0.06, 34.29), "Taita-Taveta": (-3.40, 38.36),
    "Tana River": (-1.50, 40.03), "Tharaka-Nithi": (-0.30, 37.87), "Trans Nzoia": (1.02, 34.95),
    "Turkana": (3.12, 35.60), "Uasin Gishu": (0.55, 35.30), "Vihiga": (0.05, 34.72),
    "Wajir": (1.75, 40.06), "West Pokot": (1.62, 35.12),
}

# Used as dropdown choices in forms: [("Kisii", "Kisii"), ...]
COUNTY_CHOICES = [(name, name) for name in sorted(COUNTY_COORDS)]

# Measurement units for products
UNIT_CHOICES = [
    ("kg", "Kilogram"), ("g", "Gram"), ("litre", "Litre"), ("piece", "Piece"),
    ("bag", "Bag"), ("tray", "Tray (eggs)"), ("crate", "Crate"), ("bunch", "Bunch"),
    ("bottle", "Bottle"), ("tonne", "Tonne"), ("head", "Head (animal)"),
]