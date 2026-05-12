"""Flask app factory + dev runner for the hospital booking MVP."""
import os
from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

from models import db
from routes.public import public_bp
from routes.admin import admin_bp

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)

    # Secret key — MUST be overridden via env var when deployed.
    # We fall back to a dev value locally but log a loud warning so an
    # un-configured deployment is impossible to miss.
    secret_key = os.environ.get('SECRET_KEY')
    if not secret_key:
        secret_key = 'dev-secret-change-me'
        print('[hospital_booking] WARNING: SECRET_KEY env var not set — '
              'using insecure dev fallback. Set SECRET_KEY before deploying.')
    app.config['SECRET_KEY'] = secret_key

    # SQLite under instance/ — uses an absolute path so the DB resolves the
    # same way regardless of where you run `python app.py` from.
    base_dir = os.path.abspath(os.path.dirname(__file__))
    instance_dir = os.path.join(base_dir, 'instance')
    os.makedirs(instance_dir, exist_ok=True)
    db_path = os.path.join(instance_dir, 'hospital.db')
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    csrf.init_app(app)

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')

    @app.errorhandler(404)
    def not_found(e):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('500.html'), 500

    # Create tables if missing (safe no-op if they already exist).
    with app.app_context():
        db.create_all()

    return app


if __name__ == '__main__':
    # `python app.py` is only used for local dev. On real hosts the WSGI
    # server (gunicorn / uWSGI / PythonAnywhere) imports `create_app()`
    # directly and never executes this block.
    app = create_app()
    debug = os.environ.get('FLASK_DEBUG', '1') == '1'
    app.run(host=os.environ.get('HOST', '127.0.0.1'),
            port=int(os.environ.get('PORT', '5000')),
            debug=debug)
