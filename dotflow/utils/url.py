"""URL checks for credentials sent over the network."""

from urllib.parse import urlsplit

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_secure_url(url: str) -> bool:
    """``https`` anywhere, plain ``http`` only on the local machine."""
    parts = urlsplit(url)

    if parts.scheme == "https":
        return bool(parts.hostname)

    return parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS


def is_web_url(url: str) -> bool:
    return urlsplit(url).scheme in ("http", "https")
