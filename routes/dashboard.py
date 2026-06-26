from flask import Blueprint, render_template

from ai.predictive import get_hotspots, monthly_trends
from models.issue_model import Issue
from models.user_model import User

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
def dashboard():
    stats = Issue.stats()
    leaderboard = User.leaderboard(10)
    hotspots = get_hotspots(5)
    trends = monthly_trends()
    recent = Issue.find_all(limit=10)
    return render_template(
        "dashboard.html",
        stats=stats,
        leaderboard=leaderboard,
        hotspots=hotspots,
        trends=trends,
        recent_issues=recent,
    )


@dashboard_bp.route("/leaderboard")
def leaderboard():
    leaders = User.leaderboard(20)
    return render_template("leaderboard.html", leaders=leaders)
