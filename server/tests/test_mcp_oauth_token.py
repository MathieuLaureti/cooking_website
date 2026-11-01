"""OAuth token exchange — RFC 8707 resource URL normalization."""

import base64
import hashlib
import secrets
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.mcp_oauth_config import mcp_resource_url
from app.mcp_oauth_store import AuthCodeRecord

REDIRECT_URI = "http://127.0.0.1:8787/callback"


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(32)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


@pytest.mark.asyncio
async def test_token_accepts_resource_with_trailing_slash(
    client: AsyncClient, test_users: dict
) -> None:
    reg = await client.post(
        "/oauth/register",
        json={
            "redirect_uris": [REDIRECT_URI],
            "token_endpoint_auth_method": "none",
        },
    )
    assert reg.status_code == 201
    client_id = reg.json()["client_id"]
    verifier, challenge = _pkce_pair()
    admin = test_users["admin"]
    canonical = mcp_resource_url()
    slash_variant = f"{canonical}/"

    record = AuthCodeRecord(
        client_id=client_id,
        user_id=admin.id,
        redirect_uri=REDIRECT_URI,
        code_challenge=challenge,
        scope="mcp offline_access",
        resource=canonical,
    )

    with patch(
        "app.router.mcp_oauth.pop_auth_code",
        new=AsyncMock(return_value=record),
    ):
        response = await client.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "redirect_uri": REDIRECT_URI,
                "code": "test-code",
                "code_verifier": verifier,
                "resource": slash_variant,
            },
        )
    assert response.status_code == 200
    assert response.json().get("access_token")


@pytest.mark.asyncio
async def test_token_rejects_wrong_resource(client: AsyncClient, test_users: dict) -> None:
    reg = await client.post(
        "/oauth/register",
        json={
            "redirect_uris": [REDIRECT_URI],
            "token_endpoint_auth_method": "none",
        },
    )
    client_id = reg.json()["client_id"]
    verifier, challenge = _pkce_pair()
    admin = test_users["admin"]
    record = AuthCodeRecord(
        client_id=client_id,
        user_id=admin.id,
        redirect_uri=REDIRECT_URI,
        code_challenge=challenge,
        scope="mcp",
        resource=mcp_resource_url(),
    )

    with patch(
        "app.router.mcp_oauth.pop_auth_code",
        new=AsyncMock(return_value=record),
    ):
        response = await client.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "redirect_uri": REDIRECT_URI,
                "code": "test-code",
                "code_verifier": verifier,
                "resource": "https://evil.example/mcp",
            },
        )
    assert response.status_code == 400
