"""Detect duplicate/nearby issues by location and description similarity."""

import re
from difflib import SequenceMatcher

from models.issue_model import Issue


def _text_similarity(a, b):
    a = re.sub(r"\s+", " ", a.lower().strip())
    b = re.sub(r"\s+", " ", b.lower().strip())
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def find_duplicates(latitude, longitude, description, radius_meters=150):
    """
    Compare location + description against open issues nearby.
    Returns list of potential duplicates with similarity scores.
    """
    nearby = Issue.find_nearby(longitude, latitude, radius_meters)
    duplicates = []

    for issue in nearby:
        desc_sim = _text_similarity(description, issue.get("description", ""))
        cat_match = 1.0 if issue.get("category") else 0.5
        combined = desc_sim * 0.7 + cat_match * 0.3

        if combined >= 0.5:
            duplicates.append(
                {
                    "issue": issue,
                    "similarity": round(combined * 100),
                    "distance_note": "Within 150m",
                }
            )

    duplicates.sort(key=lambda x: x["similarity"], reverse=True)
    return duplicates


def best_duplicate_match(latitude, longitude, description):
    matches = find_duplicates(latitude, longitude, description)
    if matches and matches[0]["similarity"] >= 70:
        return matches[0]["issue"]["_id"], matches[0]["similarity"]
    return None, 0
