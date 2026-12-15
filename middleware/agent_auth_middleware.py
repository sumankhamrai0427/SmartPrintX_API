import hashlib
import hmac
import time
from datetime import datetime, timezone
from functools import wraps
from flask import g, request
from models.agent import Agent
from models.agent_token import AgentToken
from utils.response import error_response
from utils.security import hash_token


def require_agent_auth(fn):
    """Authenticate SmartPrintX.Agent via Bearer token + Device UID + HMAC-SHA256 signature."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        device_uid = request.headers.get("X-Device-UID", "").strip()
        ts_header = request.headers.get("X-Timestamp", "").strip()
        sig_header = request.headers.get("X-Signature", "").strip().lower()

        if not auth_header.startswith("Bearer ") or not device_uid or not ts_header or not sig_header:
            return error_response("Missing agent authentication headers", 401)

        try:
            ts = int(ts_header)
        except ValueError:
            return error_response("Invalid X-Timestamp header", 401)

        if abs(int(time.time()) - ts) > 300:
            return error_response("Agent request timestamp expired", 401)

        raw_token = auth_header[7:].strip()
        token_record = AgentToken.query.filter_by(token_hash=hash_token(raw_token), revoked_at=None).first()
        if not token_record:
            return error_response("Invalid or revoked agent token", 401)

        now = datetime.now(timezone.utc)
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < now:
            return error_response("Agent token expired", 401)

        agent = Agent.query.filter_by(id=token_record.agent_id, device_uid=device_uid).first()
        if not agent or agent.status == "revoked":
            return error_response("Agent not found or revoked", 401)

        body_sha256 = hashlib.sha256(request.get_data() or b"").hexdigest()
        canonical = f"{request.method.upper()}{request.path}{ts_header}{body_sha256}"
        expected_sig = hmac.new(
            agent.signing_secret.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest().lower()

        if not hmac.compare_digest(expected_sig, sig_header):
            return error_response("Invalid agent request signature", 401)

        g.agent = agent
        g.store_id = agent.store_id
        return fn(*args, **kwargs)

    return wrapper
