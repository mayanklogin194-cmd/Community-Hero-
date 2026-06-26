from flask import Flask
from flask_login import LoginManager

from config import Config

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "info"


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    login_manager.init_app(app)

    from routes.auth import auth_bp
    from routes.issues import issues_bp
    from routes.dashboard import dashboard_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(issues_bp)
    app.register_blueprint(dashboard_bp)

    @app.route("/")
    def index():
        from flask import render_template
        from models.issue_model import Issue

        recent = Issue.find_all(limit=6)
        stats = Issue.stats()
        return render_template("index.html", recent_issues=recent, stats=stats)

    @login_manager.user_loader
    def load_user(user_id):
        from models.user_model import User

        user_data = User.find_by_id(user_id)
        if not user_data:
            return None
        return UserSession(user_data)

    return app


class UserSession:
    """Flask-Login compatible user wrapper."""

    def __init__(self, data):
        self.id = data["_id"]
        self.name = data["name"]
        self.email = data["email"]
        self.points = data.get("points", 0)
        self.badge = data.get("badge", "New Citizen")
        self._is_active = True
        self._is_authenticated = True
        self._is_anonymous = False

    def get_id(self):
        return str(self.id)

    @property
    def is_active(self):
        return self._is_active

    @property
    def is_authenticated(self):
        return self._is_authenticated

    @property
    def is_anonymous(self):
        return self._is_anonymous
