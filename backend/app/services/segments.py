from datetime import date

AGE_BANDS = ((18, "<18"), (25, "18-24"), (35, "25-34"), (45, "35-44"), (55, "45-54"))


def age_band(birth_date: date, today: date | None = None) -> str:
    today = today or date.today()
    age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    for upper_bound, label in AGE_BANDS:
        if age < upper_bound:
            return label
    return "55+"


def segment_key(country_code: str | None, gender: str | None, birth_date: date | None) -> str | None:
    """'<country>|<gender>|<age band>'; users missing any part get no segment."""
    if not country_code or not gender or not birth_date:
        return None
    return f"{country_code}|{gender}|{age_band(birth_date)}"
