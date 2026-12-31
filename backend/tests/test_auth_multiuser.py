import uuid

import pytest
from fastapi import HTTPException

from app.api.auth import check_rate_limit, parse_user_uuid, require_admin
from app.config import get_settings
from app.db.models import DEFAULT_USER_ID


def test_parse_user_uuid():
    assert parse_user_uuid(None) == DEFAULT_USER_ID
    assert parse_user_uuid("") == DEFAULT_USER_ID
    uid = uuid.uuid4()
    assert parse_user_uuid(str(uid)) == uid
    with pytest.raises(HTTPException) as exc:
        parse_user_uuid("not-a-uuid")
    assert exc.value.status_code == 400


def test_require_admin_behavior(monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "admin_token", "")
    # Open in local dev mode when empty
    require_admin(None)

    monkeypatch.setattr(cfg, "admin_token", "secret-123")
    with pytest.raises(HTTPException) as exc:
        require_admin(None)
    assert exc.value.status_code == 403

    with pytest.raises(HTTPException) as exc2:
        require_admin("wrong-token")
    assert exc2.value.status_code == 403

    # Succeeds with matching token
    require_admin("secret-123")


def test_check_rate_limit():
    bucket = f"test:{uuid.uuid4()}"
    assert check_rate_limit(bucket, limit=2, window_seconds=60) is True
    assert check_rate_limit(bucket, limit=2, window_seconds=60) is True
    assert check_rate_limit(bucket, limit=2, window_seconds=60) is False
