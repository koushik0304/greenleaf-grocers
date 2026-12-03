import os
import secrets

from flask import Flask, abort, render_template, request, session

from . import database


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.path.join(app.root_path, "..", "greenleaf.db"),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        CSRF_ENABLED=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})
    app.teardown_appcontext(database.close_db)

    @app.before_request
    def csrf_protect():
        if request.method == "POST" and app.config["CSRF_ENABLED"]:
            token = session.get("csrf")
            if not token or request.form.get("csrf") != token:
                abort(400)

    @app.context_processor
    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return {"csrf": session["csrf"]}

    from .routes import bp
    app.register_blueprint(bp)

    for code, message in [(400, "That request was not valid. Reload the page and try again."),
                          (403, "You do not have permission to view this page."),
                          (404, "Page not found."),
                          (413, "The file is too large (limit 2 MB)."),
                          (500, "Something went wrong. Please try again.")]:
        app.register_error_handler(
            code, lambda e, m=message, c=code: (render_template("error.html", message=m), c))

    with app.app_context():
        database.init_db()
    return app
