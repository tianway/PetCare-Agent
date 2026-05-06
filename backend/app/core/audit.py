import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import decode_access_token
from app.models.entities import AdminUser, AuditLog

logger = logging.getLogger(__name__)

WRITE_METHODS = {"POST", "PUT", "DELETE", "PATCH"}
ADMIN_PREFIX = "/api/admin/"

# For test injection of session factory
_session_factory_override = None


def set_session_factory(factory):
    global _session_factory_override
    _session_factory_override = factory


class AuditLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        if request.method not in WRITE_METHODS:
            return response
        if not request.url.path.startswith(ADMIN_PREFIX):
            return response

        # Parse token (best-effort, failure doesn't affect response)
        user_id = None
        username = None
        role = None
        auth = request.headers.get("authorization")
        if auth and auth.lower().startswith("bearer "):
            token = auth.split(None, 1)[1]
            try:
                payload = decode_access_token(token)
                username = payload.get("sub")
                role = payload.get("role")
            except Exception:
                pass

        # Write to DB (failure logged but doesn't affect response)
        try:
            from app.core.database import SessionLocal

            if _session_factory_override is not None:
                db = _session_factory_override()
            else:
                db = SessionLocal()
            try:
                if username:
                    user = db.query(AdminUser).filter(AdminUser.username == username).first()
                    user_id = user.id if user else None
                log = AuditLog(
                    user_id=user_id,
                    username=username,
                    role=role,
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    ip=request.client.host if request.client else None,
                )
                db.add(log)
                db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.warning("audit log write failed: %s", exc)

        return response