import json
import logging
import re
import time
import uuid
from threading import Lock

logger = logging.getLogger("alpine_club.access")

SENSITIVE_KEYS = re.compile(
    r"(password|passwd|token|secret|authorization|api[_-]?key|cookie)",
    re.IGNORECASE,
)

# Простые потокобезопасные счетчики для /metrics (совместимо с Prometheus text format)
_metrics_lock = Lock()
_http_requests_total = {}
_http_errors_total = {}
_http_request_duration_sum = {}
_http_request_duration_count = {}


def sanitize_data(data):
    """Рекурсивно заменяет значения секретных полей на [REDACTED]."""
    if isinstance(data, dict):
        return {
            k: ("[REDACTED]" if SENSITIVE_KEYS.search(str(k)) else sanitize_data(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [sanitize_data(item) for item in data]
    return data


class StructuredLoggingAndMetricsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.request_id = request_id
        start_time = time.monotonic()
        status_code = 500
        event_type = "http_request"

        try:
            response = self.get_response(request)
            status_code = response.status_code
            response["X-Request-ID"] = request_id
            return response
        except Exception as exc:
            event_type = "http_exception"
            logger.error(
                json.dumps(
                    {
                        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "level": "ERROR",
                        "event_type": event_type,
                        "method": request.method,
                        "path": request.path,
                        "status_code": 500,
                        "result": "error",
                        "request_id": request_id,
                        "error_type": type(exc).__name__,
                    },
                    ensure_ascii=False,
                )
            )
            raise
        finally:
            duration = time.monotonic() - start_time
            duration_ms = round(duration * 1000, 2)
            result = "success" if status_code < 400 else "error"

            # Не засоряем логи частым опросом /metrics и /health/
            if request.path not in ("/metrics", "/health/"):
                log_entry = {
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "level": "INFO" if status_code < 400 else ("WARNING" if status_code < 500 else "ERROR"),
                    "event_type": event_type,
                    "method": request.method,
                    "path": request.path,
                    "query": sanitize_data(dict(request.GET)),
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "result": result,
                    "request_id": request_id,
                }
                logger.info(json.dumps(log_entry, ensure_ascii=False))

            key = (request.method, request.path, str(status_code))
            with _metrics_lock:
                _http_requests_total[key] = _http_requests_total.get(key, 0) + 1
                if status_code >= 400:
                    _http_errors_total[key] = _http_errors_total.get(key, 0) + 1
                _http_request_duration_sum[request.path] = (
                    _http_request_duration_sum.get(request.path, 0.0) + duration
                )
                _http_request_duration_count[request.path] = (
                    _http_request_duration_count.get(request.path, 0) + 1
                )


def metrics_view(request):
    from django.http import HttpResponse
    from django.db import connection

    lines = [
        "# HELP alpine_app_up Состояние приложения (1 = работает).",
        "# TYPE alpine_app_up gauge",
        "alpine_app_up 1",
    ]

    # Предметная метрика: количество восхождений (ascents) или пользователей, если таблицы еще нет
    ascents_count = 0
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM ascents_ascents")
            ascents_count = cursor.fetchone()[0]
    except Exception:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM auth_user")
                ascents_count = cursor.fetchone()[0]
        except Exception:
            ascents_count = 0

    lines.extend(
        [
            "# HELP alpine_club_ascents_total Общее количество записей восхождений в БД.",
            "# TYPE alpine_club_ascents_total gauge",
            f"alpine_club_ascents_total {ascents_count}",
            "# HELP http_requests_total Общее количество HTTP-запросов.",
            "# TYPE http_requests_total counter",
        ]
    )

    with _metrics_lock:
        for (method, path, status), val in _http_requests_total.items():
            lines.append(
                f'http_requests_total{{method="{method}",path="{path}",status="{status}"}} {val}'
            )
        lines.append("# HELP http_errors_total Общее количество ошибочных HTTP-запросов (4xx/5xx).")
        lines.append("# TYPE http_errors_total counter")
        for (method, path, status), val in _http_errors_total.items():
            lines.append(
                f'http_errors_total{{method="{method}",path="{path}",status="{status}"}} {val}'
            )
        lines.append("# HELP http_request_duration_seconds Суммарное время ответа и число запросов.")
        lines.append("# TYPE http_request_duration_seconds summary")
        for path, total_sec in _http_request_duration_sum.items():
            cnt = _http_request_duration_count.get(path, 1)
            lines.append(f'http_request_duration_seconds_sum{{path="{path}"}} {total_sec:.6f}')
            lines.append(f'http_request_duration_seconds_count{{path="{path}"}} {cnt}')

    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; version=0.0.4")
