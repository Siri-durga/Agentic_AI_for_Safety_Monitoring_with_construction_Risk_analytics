from typing import List, Dict, Any, Optional
from collections import Counter
from app.models import Hazard

def calculate_hazard_score(severity: int, likelihood: int) -> int:
    """Hazard score = severity * likelihood (range 1–25)."""
    sev = max(1, min(5, severity))
    lik = max(1, min(5, likelihood))
    return sev * lik

def get_risk_band(score: int) -> str:
    """Risk band based on 0-100 score."""
    if score >= 75:
        return "Critical"
    elif score >= 50:
        return "Elevated"
    elif score >= 25:
        return "Moderate"
    return "Low"

def calculate_project_risk_score(hazards: List[Hazard]) -> Dict[str, Any]:
    """
    Project site risk score (0–100) =
    min(100, round( (sum of hazard_score of all non-Resolved hazards) / (open_count * 25) * 60 + min(open_count, 10) * 4 ))
    if open_count == 0 the score is 0.
    Returns {score, band, open_hazards, top_category}
    """
    # Active hazards are those not Resolved
    active_hazards = [h for h in hazards if h.status != "Resolved"]
    open_count = len(active_hazards)

    if open_count == 0:
        return {
            "score": 0,
            "band": "Low",
            "open_hazards": 0,
            "top_category": None
        }

    sum_scores = sum(h.hazard_score for h in active_hazards)
    ratio_part = (sum_scores / (open_count * 25.0)) * 60.0
    volume_part = min(open_count, 10) * 4.0
    raw_score = ratio_part + volume_part
    score = min(100, max(0, round(raw_score)))
    band = get_risk_band(score)

    # Calculate top category by frequency among active hazards
    categories = [h.category for h in active_hazards if h.category]
    top_category = None
    if categories:
        counts = Counter(categories)
        top_category = counts.most_common(1)[0][0]

    return {
        "score": score,
        "band": band,
        "open_hazards": open_count,
        "top_category": top_category
    }

def calculate_portfolio_risk_score(project_scores: List[int]) -> Dict[str, Any]:
    """
    Portfolio score = average of project scores.
    """
    if not project_scores:
        return {
            "score": 0,
            "band": "Low"
        }

    avg_score = round(sum(project_scores) / len(project_scores))
    score = min(100, max(0, avg_score))
    return {
        "score": score,
        "band": get_risk_band(score)
    }
