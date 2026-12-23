"""Logs for operators: one JSON object per line, tied to the request.

Every answer carries an X-Request-ID; the same value is in each log line that
the request caused, so a user's report can be matched with the log. Request
bodies, query strings, cookies and passwords are never logged.
"""

import json
import logging
import time
import traceback
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

request_id: ContextVar[str] = ContextVar("request_id", default="")
access = logging.getLogger("spimis.access")

_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "request", "taskName"}
QUIET_PATHS = ("/api/health/",)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if request_id.get():
            line["request_id"] = request_id.get()
        line |= {k: v for k, v in vars(record).items() if k not in _STANDARD}
        if record.exc_info:
            line["error"] = "".join(traceback.format_exception(*record.exc_info))
        return json.dumps(line, ensure_ascii=False, default=str)


class RequestLogMiddleware:
    """Outermost middleware: names the request and writes one line about it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = request_id.set(uuid.uuid4().hex)
        started = time.monotonic()
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request_id.get()
            if not request.path.startswith(QUIET_PATHS) or response.status_code >= 500:
                self._write(request, response, started)
            return response
        finally:
            request_id.reset(token)

    def _write(self, request, response, started):
        from .signals import client_ip

        # DRF signs people in on its own request object and copies the user here.
        user = getattr(request, "user", None)
        access.info(
            "%s %s %s",
            request.method,
            request.path,
            response.status_code,
            extra={
                "status": response.status_code,
                "ms": round((time.monotonic() - started) * 1000),
                "user_id": getattr(user, "pk", None),
                "ip": client_ip(request),
            },
        )
