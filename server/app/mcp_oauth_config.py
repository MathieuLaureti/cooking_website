"""Public OAuth / MCP URLs (PUBLIC_BASE_URL includes homelab /recipes prefix in prod)."""

from __future__ import annotations

import os


def public_base_url() -> str:
    return os.getenv("PUBLIC_BASE_URL", "http://localhost:81").rstrip("/")


def oauth_issuer() -> str:
    return public_base_url()


def oauth_jwks_url() -> str:
    return f"{public_base_url()}/.well-known/jwks.json"


def mcp_resource_url() -> str:
    # RFC 9728 resource identifier (no trailing slash). Clients still POST to /mcp/.
    return f"{public_base_url()}/mcp"


def mcp_resource_matches(url: str | None) -> bool:
    """True if url is absent or equivalent to the canonical MCP resource (slash variants ok)."""
    if url is None or not str(url).strip():
        return True
    normalized = str(url).strip().rstrip("/")
    return normalized == mcp_resource_url()


def canonical_mcp_resource(url: str) -> str:
    """Return canonical resource id; raises ValueError if not this MCP server."""
    if not mcp_resource_matches(url):
        raise ValueError("not an MCP resource URL for this server")
    return mcp_resource_url()


def oauth_protected_resource_metadata_url() -> str:
    return f"{public_base_url()}/.well-known/oauth-protected-resource"


def oauth_authorization_server_metadata_url() -> str:
    return f"{public_base_url()}/.well-known/oauth-authorization-server"


def oauth_authorize_url() -> str:
    return f"{public_base_url()}/oauth/authorize"


def oauth_token_url() -> str:
    return f"{public_base_url()}/oauth/token"


def oauth_register_url() -> str:
    return f"{public_base_url()}/oauth/register"


def mcp_oauth_enabled() -> bool:
    return bool(public_base_url())
