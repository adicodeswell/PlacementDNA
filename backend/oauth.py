"""Minimal Google & GitHub OAuth 2.0 helpers using httpx."""

from urllib.parse import urlencode

import httpx
from fastapi import HTTPException

from config import get_settings


def _provider_creds(provider: str) -> tuple[str, str]:
    settings = get_settings()
    if provider == "google":
        cid, csec = settings.google_client_id, settings.google_client_secret
    elif provider == "github":
        cid, csec = settings.github_client_id, settings.github_client_secret
    else:
        raise HTTPException(status_code=400, detail="Unsupported OAuth provider")

    if not cid or not csec:
        raise HTTPException(
            status_code=400,
            detail=f"{provider.title()} OAuth is not configured in backend/.env",
        )
    return cid, csec


def get_authorize_url(provider: str) -> str:
    """Build the OAuth authorization URL for Google or GitHub."""
    cid, _ = _provider_creds(provider)
    settings = get_settings()
    redirect_uri = f"{settings.oauth_redirect_base}/auth/oauth/{provider}/callback"

    if provider == "google":
        params = urlencode(
            {
                "client_id": cid,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
            }
        )
        return f"https://accounts.google.com/o/oauth2/v2/auth?{params}"

    params = urlencode(
        {
            "client_id": cid,
            "redirect_uri": redirect_uri,
            "scope": "read:user user:email",
        }
    )
    return f"https://github.com/login/oauth/authorize?{params}"


def exchange_oauth_code(provider: str, code: str) -> dict:
    """Exchange an authorization code for the user's email, name, and provider ID."""
    cid, csec = _provider_creds(provider)
    settings = get_settings()
    redirect_uri = f"{settings.oauth_redirect_base}/auth/oauth/{provider}/callback"

    if provider == "google":
        token_res = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": cid,
                "client_secret": csec,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        token_res.raise_for_status()
        access_token = token_res.json()["access_token"]
        profile = httpx.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        ).json()
        return {
            "email": profile["email"],
            "name": profile.get("name", ""),
            "sub": str(profile["id"]),
        }

    # GitHub
    token_res = httpx.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        data={
            "client_id": cid,
            "client_secret": csec,
            "code": code,
            "redirect_uri": redirect_uri,
        },
        timeout=10,
    )
    token_res.raise_for_status()
    access_token = token_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
    profile = httpx.get("https://api.github.com/user", headers=headers, timeout=10).json()
    email = profile.get("email")
    if not email:
        emails = httpx.get("https://api.github.com/user/emails", headers=headers, timeout=10).json()
        for item in emails:
            if item.get("primary") and item.get("verified"):
                email = item["email"]
                break
        if not email and emails:
            email = emails[0]["email"]

    return {
        "email": email,
        "name": profile.get("name") or profile.get("login") or "",
        "sub": str(profile["id"]),
    }
