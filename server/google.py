"""Sign in with Google, server side (OpenID Connect, authorization code).

Only the `openid` scope is asked for: Google tells us an id for the person,
no email, no name, no picture.
"""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


class SignInError(Exception):
    pass


def authorize_url(client_id, redirect, state, nonce):
    return AUTHORIZE + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code",
        "scope": "openid", "state": state, "nonce": nonce, "prompt": "select_account"})


def exchange(client_id, secret, redirect, code):
    """The id token for a code. It comes straight from Google over TLS, which is why
    OpenID Connect (core, 3.1.3.7) lets us check its claims without its signature."""
    data = urllib.parse.urlencode({
        "code": code, "client_id": client_id, "client_secret": secret,
        "redirect_uri": redirect, "grant_type": "authorization_code"}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(TOKEN, data), timeout=10) as r:
            return json.loads(r.read(64 * 1024))["id_token"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SignInError("Google did not accept the sign-in") from e


def subject(id_token, client_id, nonce, now=None):
    """Who signed in: Google's id for the person."""
    try:
        part = id_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        fine = (claims["iss"] in ISSUERS and claims["aud"] == client_id
                and claims["nonce"] == nonce and claims["exp"] > (now or time.time())
                and isinstance(claims["sub"], str) and claims["sub"])
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise SignInError("unreadable id token") from e
    if not fine:
        raise SignInError("the id token is not for us")
    return claims["sub"]
