from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException
from utils.response import error_response


def register_error_handlers(app):
    """Register global JSON error handlers for Flask."""

    @app.errorhandler(ValidationError)
    def handle_validation_error(err):
        return error_response(message="Validation failed", status_code=422, errors=err.messages)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return error_response(message=err.description or err.name, status_code=err.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        app.logger.exception("Unhandled exception: %s", err)
        return error_response(message="Internal server error", status_code=500)
