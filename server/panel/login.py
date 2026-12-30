"""Who is looking. The gate in front (oauth2-proxy) already asked Google, but the panel doesn't take
its word: it checks Google's signature on the token itself. A header alone opens nothing."""
import jwt

KEYS = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ["https://accounts.google.com", "accounts.google.com"]


class Refused(Exception):
    pass


class Login:
    """keys: gives the public key for a token (jwt.PyJWKClient)."""

    def __init__(self, client, email, keys=None):
        if not client or "@" not in email:
            raise RuntimeError("the panel needs GOOGLE_CLIENT_ID and PANEL_EMAIL")
        self.client, self.email = client, email.lower()
        self.keys = keys or jwt.PyJWKClient(KEYS, cache_keys=True, timeout=5)

    def who(self, authorization):
        """The address that signed in, or Refused."""
        kind, _, token = authorization.partition(" ")
        if kind.lower() != "bearer" or not token:
            raise Refused("no token")
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["RS256"], audience=self.client, issuer=ISSUERS, leeway=10,
                                options={"require": ["exp", "iat", "aud", "iss", "sub", "email"]})
        except jwt.PyJWTError as e:
            raise Refused(type(e).__name__) from e
        if claims.get("email_verified") is not True or str(claims["email"]).lower() != self.email:
            raise Refused("somebody else")
        return self.email
