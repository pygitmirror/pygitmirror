"""Removing the token of a request from what a server answers."""

import base64
import binascii

# Shorter ones are no tokens, and would be found inside ordinary words.
_SHORTEST = 6


def hide_secrets(text: str, authorization: str | None) -> str:
    """Hide the credentials of an ``Authorization`` header in a text.

    A server can repeat the token which it refuses: Forgejo does. Its answer
    ends up in an error message and from there in a log.

    :param text: a text which came from the server
    :param authorization: the value of the header which was sent, if any
    :returns: the text with ``***`` in place of the credentials
    """
    credentials = (authorization or "").partition(" ")[2].strip()
    secrets = {credentials}
    try:
        # A Basic header holds "user:token"; the user is no secret.
        decoded = base64.b64decode(credentials, validate=True).decode()
        secrets |= {decoded, decoded.partition(":")[2]}
    except (binascii.Error, UnicodeDecodeError):
        pass
    for secret in sorted(secrets, key=len, reverse=True):
        if len(secret) >= _SHORTEST:
            text = text.replace(secret, "***")
    return text
