import os
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import Config
from flask_mail import Mail
from sqlalchemy import event
from sqlalchemy.engine import Engine

mail = Mail()
db = SQLAlchemy()
migrate = Migrate()
login = LoginManager()
login.login_view = 'auth.login'
login.login_message = 'Vui lòng đăng nhập để tiếp tục.'
login.login_message_category = 'warning'
csrf = CSRFProtect()


@event.listens_for(Engine, 'connect')
def _sqlite_unicode_lower(dbapi_conn, _record):
    """SQLite chỉ hạ chữ thường cho ASCII nên ilike('%áo%') không khớp 'Áo thun'.
    Đăng ký lại lower() theo Unicode (PostgreSQL đã làm đúng sẵn)."""
    if type(dbapi_conn).__module__.startswith('sqlite3'):
        dbapi_conn.create_function(
            'lower', 1, lambda v: v.lower() if isinstance(v, str) else v,
            deterministic=True)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.ensure_ascii = False
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)

    from app import models  # noqa: F401  (để Flask-Migrate thấy các model)
    from app.utils import vnd, localtime, cart_count

    app.add_template_filter(vnd, 'vnd')
    app.add_template_filter(localtime, 'localtime')

    @app.context_processor
    def inject_globals():
        return dict(shop_name=app.config['SHOP_NAME'], cart_count=cart_count())

    from app.main import bp as main_bp
    app.register_blueprint(main_bp)
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')
    from app.cart import bp as cart_bp
    app.register_blueprint(cart_bp, url_prefix='/cart')
    from app.orders import bp as orders_bp
    app.register_blueprint(orders_bp)
    from app.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')
    from app.api import bp as api_bp
    app.register_blueprint(api_bp, url_prefix='/api')
    from app.ai import init_app as init_ai
    init_ai(app)

    from app.cli import register_cli
    register_cli(app)

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template('errors/413.html'), 413

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template('errors/500.html'), 500

    return app
