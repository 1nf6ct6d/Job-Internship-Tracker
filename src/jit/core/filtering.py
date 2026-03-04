import re

from jit.settings import get_settings


def get_active_role_keywords() -> list[str]:
    settings = get_settings()
    if settings.filter_mode == "strict_de":
        return settings.strict_de_keywords
    return settings.role_keywords


def is_target_internship(title: str) -> bool:
    """MVP filter: title must match internship marker and target role marker."""
    text = title.lower()
    settings = get_settings()
    internship_keywords = [kw.lower().strip() for kw in settings.internship_keywords if kw.strip()]
    role_keywords = [kw.lower().strip() for kw in get_active_role_keywords() if kw.strip()]

    internship_match = False
    for keyword in internship_keywords:
        if len(keyword) <= 2:
            # Avoid noisy matches like "de" in random words.
            if re.search(rf"\b{re.escape(keyword)}\b", text):
                internship_match = True
                break
            continue

        if keyword in text:
            internship_match = True
            break

    if not internship_match:
        return False

    for keyword in role_keywords:
        if len(keyword) <= 2:
            if re.search(rf"\b{re.escape(keyword)}\b", text):
                return True
            continue

        if keyword in text:
            return True

    return False
