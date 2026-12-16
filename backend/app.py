from flask import Flask, jsonify
from sessions import blp as sessions_blp
from metrics import blp as metrics_blp
from captcha import blp as captcha_blp, page_blp as captcha_page_blp
from guard import blp as guard_blp
from pathlib import Path
from machinelearning.classifier import DEFAULT_ARTIFACTS_DIRECTORY, load_models

from flask_smorest import Api


def create_app():
    app = Flask(__name__)

    app.config["API_TITLE"] = "Browser Classification API"
    app.config["API_VERSION"] = "1.0.0"
    app.config["OPENAPI_VERSION"] = "3.2.0"

    app.config["OPENAPI_URL_PREFIX"] = "/"
    app.config["OPENAPI_JSON_PATH"] = "openapi.json"
    app.config["OPENAPI_SWAGGER_UI_PATH"] = "/swagger"
    app.config["OPENAPI_SWAGGER_UI_URL"] = (
        "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"
    )

    api = Api(app)
    api.register_blueprint(sessions_blp)
    api.register_blueprint(metrics_blp)
    api.register_blueprint(captcha_blp)
    api.register_blueprint(guard_blp)
    app.register_blueprint(captcha_page_blp)

    if (DEFAULT_ARTIFACTS_DIRECTORY / "scalers.json").is_file():
        app.extensions["ml_models"] = load_models(DEFAULT_ARTIFACTS_DIRECTORY)

    return app

app = create_app()