"""Core functions for Swimlane 10 API interaction."""

# IGNORE: pylint use of global
# pylint: disable=W0603

import ssl
import aiohttp

ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

_SESSION = None
_URL = None
_TOKEN = None


def configure(url, token):
    """Configure the API URL and token."""
    global _URL, _TOKEN
    _URL = url
    _TOKEN = token


def get_session():
    """Get or create a shared aiohttp ClientSession."""
    global _SESSION
    if _SESSION is None or _SESSION.closed:
        if _TOKEN is None:
            raise ValueError("API token not configured. Call configure() first.")
        headers = {
            "Accept": "application/json",
            "Private-Token": _TOKEN,
        }
        _SESSION = aiohttp.ClientSession(headers=headers)
    return _SESSION


async def fetch(session, endpoint):
    """Generic Swimlane 10 GET /api/{endpoint}."""
    if _URL is None:
        raise ValueError("API URL not configured. Call configure() first.")
    async with session.get(f"{_URL}/api/{endpoint}", ssl=ssl_context) as response:
        return await response.json()


async def close_session():
    """Close the shared aiohttp ClientSession if open."""
    global _SESSION
    if _SESSION is not None and not _SESSION.closed:
        await _SESSION.close()
