"""Severity scoring engine combining multiple signals."""

SEVERITY_WEIGHTS = {
    "Pothole": {"base": 60, "safety_risk": 70},
    "Garbage": {"base": 40, "safety_risk": 30},
    "Water Leakage": {"base": 80, "safety_risk": 85},
    "Broken Streetlight": {"base": 50, "safety_risk": 55},
    "Damaged Road": {"base": 65, "safety_risk": 60},
    "Fallen Tree": {"base": 85, "safety_risk": 90},
    "Other": {"base": 45, "safety_risk": 40},
}


def compute_priority_score(category, severity, verification_score, verification_count):
    """
    Priority Score = Severity × Impact × Verification
    """
    weights = SEVERITY_WEIGHTS.get(category, SEVERITY_WEIGHTS["Other"])
    severity_mult = {"Low": 0.5, "Medium": 1.0, "High": 1.5}.get(severity, 1.0)
    impact = weights["base"] * severity_mult
    verification_factor = 1.0
    if verification_count > 0:
        verification_factor = 0.5 + (verification_score / 100) * 0.5
    return min(100, int(impact * verification_factor / 100 * 100))


def recommend_action(priority_score, category):
    if priority_score >= 80:
        return "Immediate Repair", "Deploy team within 2 hours"
    if priority_score >= 60:
        return "Schedule Repair", "Assign within 24 hours"
    if priority_score >= 40:
        return "Monitor", "Review within 48 hours"
    return "Low Priority", "Add to maintenance queue"


def estimate_resources(category):
    resources = {
        "Pothole": {"team": "Road Crew A", "time": "2 hours", "equipment": "Asphalt mixer, compactor"},
        "Garbage": {"team": "Sanitation Unit B", "time": "1 hour", "equipment": "Garbage truck"},
        "Water Leakage": {"team": "Water Board Team", "time": "3 hours", "equipment": "Water pump, pipes"},
        "Broken Streetlight": {"team": "Electrical Team", "time": "1.5 hours", "equipment": "Crane, bulbs"},
        "Damaged Road": {"team": "Road Crew A", "time": "4 hours", "equipment": "Road roller"},
        "Fallen Tree": {"team": "Parks & Forestry", "time": "2 hours", "equipment": "Chainsaw, crane"},
    }
    return resources.get(category, {"team": "General Team", "time": "2 hours", "equipment": "Standard toolkit"})
