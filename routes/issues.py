import os
import uuid

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ai.duplicate_detector import best_duplicate_match, find_duplicates
from ai.image_classifier import classify_issue
from ai.severity_predictor import compute_priority_score, estimate_resources, recommend_action
from config import Config
from models.issue_model import Issue
from models.user_model import User
from models.verification_model import Verification

issues_bp = Blueprint("issues", __name__)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


@issues_bp.route("/report", methods=["GET", "POST"])
@login_required
def report():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        latitude = request.form.get("latitude")
        longitude = request.form.get("longitude")
        address = request.form.get("address", "").strip()
        join_existing = request.form.get("join_existing")
        join_issue_id = request.form.get("join_issue_id")
        force_new = request.form.get("force_new")
        image_path_existing = request.form.get("image_path_existing")

        if not description or not latitude or not longitude:
            flash("Description and location are required.", "danger")
            return redirect(url_for("issues.report"))

        image_path = image_path_existing or None
        if "image" in request.files:
            file = request.files["image"]
            if file and file.filename and allowed_file(file.filename):
                ext = file.filename.rsplit(".", 1)[1].lower()
                filename = f"{uuid.uuid4().hex}.{ext}"
                full_path = os.path.join(Config.UPLOAD_FOLDER, filename)
                file.save(full_path)
                image_path = f"uploads/{filename}"

        ai_result = classify_issue(
            image_path=os.path.join("static", image_path) if image_path else None,
            description=description,
        )

        dup_id, dup_score = best_duplicate_match(float(latitude), float(longitude), description)

        if dup_id and not force_new and join_existing != "yes":
            duplicates = find_duplicates(float(latitude), float(longitude), description)
            return render_template(
                "duplicate_warning.html",
                duplicates=duplicates,
                form_data=request.form,
                ai_result=ai_result,
                image_path=image_path,
            )

        target_id = join_issue_id or dup_id
        if join_existing == "yes" and target_id:
            Verification.create(current_user.id, target_id, "up", "Joined existing report")
            Issue.add_verification(target_id, "up")
            User.add_points(current_user.id, Config.POINTS["verify"])
            User.increment_stat(current_user.id, "verifications_count")
            flash("You joined an existing report. +5 points!", "success")
            return redirect(url_for("issues.detail", issue_id=target_id))

        data = {
            "title": title or f"{ai_result['category']} Report",
            "description": description,
            "latitude": latitude,
            "longitude": longitude,
            "address": address,
            "image_path": image_path,
        }

        issue = Issue.create(current_user.id, data, ai_result, duplicate_of=dup_id if force_new else None)
        User.add_points(current_user.id, Config.POINTS["report"])
        User.increment_stat(current_user.id, "reports_count")

        action, note = recommend_action(ai_result["priority_score"], ai_result["category"])
        flash(
            f"Issue reported! AI classified as {ai_result['category']} "
            f"({ai_result['confidence']}% confidence). +10 points! "
            f"Recommended: {action}",
            "success",
        )
        return redirect(url_for("issues.detail", issue_id=issue["_id"]))

    return render_template("report_issue.html", categories=Config.ISSUE_CATEGORIES)


@issues_bp.route("/issues")
def list_issues():
    category = request.args.get("category")
    status = request.args.get("status")
    filters = {}
    if category:
        filters["category"] = category
    if status:
        filters["status"] = status
    issues = Issue.find_all(filters)
    return render_template(
        "issues.html",
        issues=issues,
        categories=Config.ISSUE_CATEGORIES,
        statuses=Config.STATUS_FLOW,
        selected_category=category,
        selected_status=status,
    )


@issues_bp.route("/issues/<issue_id>")
def detail(issue_id):
    issue = Issue.find_by_id(issue_id)
    if not issue:
        flash("Issue not found.", "danger")
        return redirect(url_for("issues.list_issues"))

    reporter = User.find_by_id(issue["user_id"])
    verifications = Verification.for_issue(issue_id)
    has_verified = False
    if current_user.is_authenticated:
        has_verified = Verification.has_verified(current_user.id, issue_id)

    resources = estimate_resources(issue.get("category", "Other"))
    action, action_note = recommend_action(
        issue.get("priority_score", 50), issue.get("category", "Other")
    )

    return render_template(
        "issue_detail.html",
        issue=issue,
        reporter=reporter,
        verifications=verifications,
        has_verified=has_verified,
        resources=resources,
        recommended_action=action,
        action_note=action_note,
    )


@issues_bp.route("/issues/<issue_id>/verify", methods=["POST"])
@login_required
def verify(issue_id):
    vote = request.form.get("vote", "up")
    comment = request.form.get("comment", "")

    if Verification.has_verified(current_user.id, issue_id):
        flash("You already verified this issue.", "warning")
        return redirect(url_for("issues.detail", issue_id=issue_id))

    if Verification.create(current_user.id, issue_id, vote, comment):
        Issue.add_verification(issue_id, vote)
        User.add_points(current_user.id, Config.POINTS["verify"])
        User.increment_stat(current_user.id, "verifications_count")
        flash("Thank you for verifying! +5 points.", "success")
    else:
        flash("Could not record verification.", "danger")

    return redirect(url_for("issues.detail", issue_id=issue_id))


@issues_bp.route("/issues/<issue_id>/status", methods=["POST"])
@login_required
def update_status(issue_id):
    new_status = request.form.get("status")
    note = request.form.get("note", "")

    if new_status not in Config.STATUS_FLOW:
        flash("Invalid status.", "danger")
        return redirect(url_for("issues.detail", issue_id=issue_id))

    Issue.update_status(issue_id, new_status, current_user.name, note)

    if new_status == "Resolved":
        Issue.resolve(issue_id)
        reporter_id = Issue.find_by_id(issue_id)["user_id"]
        User.add_points(reporter_id, Config.POINTS["confirm_resolution"])

    flash(f"Status updated to {new_status}.", "success")
    return redirect(url_for("issues.detail", issue_id=issue_id))


@issues_bp.route("/map")
def map_view():
    category = request.args.get("category")
    status = request.args.get("status")
    filters = {}
    if category:
        filters["category"] = category
    if status:
        filters["status"] = status
    geojson = Issue.for_map(filters)
    return render_template(
        "map.html",
        geojson=geojson,
        categories=Config.ISSUE_CATEGORIES,
        statuses=Config.STATUS_FLOW,
    )


@issues_bp.route("/api/issues/geojson")
def api_geojson():
    geojson = Issue.for_map()
    return jsonify(geojson)
