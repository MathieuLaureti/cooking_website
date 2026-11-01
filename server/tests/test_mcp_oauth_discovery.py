"""MCP OAuth discovery metadata (RFC 8414 / OIDC / Grok path-segment)."""

import pytest
from httpx import AsyncClient

from app.mcp_oauth_config import oauth_issuer


@pytest.mark.asyncio
async def test_oauth_authorization_server_metadata(client: AsyncClient) -> None:
    response = await client.get("/.well-known/oauth-authorization-server")
    assert response.status_code == 200
    body = response.json()
    assert "authorization_endpoint" in body
    assert "token_endpoint" in body
    assert "issuer" in body
    assert body.get("authorization_response_iss_parameter_supported") is True


@pytest.mark.asyncio
async def test_openid_configuration_valid_oidc(client: AsyncClient) -> None:
    response = await client.get("/.well-known/openid-configuration")
    assert response.status_code == 200
    body = response.json()
    assert body["issuer"] == oauth_issuer()
    assert "authorization_endpoint" in body
    assert "token_endpoint" in body
    assert "jwks_uri" in body
    assert "subject_types_supported" in body
    assert "id_token_signing_alg_values_supported" in body
    assert body.get("authorization_response_iss_parameter_supported") is True


@pytest.mark.asyncio
async def test_oauth_jwks(client: AsyncClient) -> None:
    response = await client.get("/.well-known/jwks.json")
    assert response.status_code == 200
    assert response.json() == {"keys": []}
