"""Tests for the per-request Referer header used by Zvuk anti-bot protection."""

from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest

from zvuk_music import Client
from zvuk_music.utils.request import API_URL, TINY_API_URL, Request
from zvuk_music.utils.request_async import Request as AsyncRequest


def _mock_response(body: bytes = b'{"data": {}}', status: int = 200) -> MagicMock:
    response = MagicMock()
    response.status_code = status
    response.content = body
    response.headers = {}
    return response


class _AsyncResponse:
    def __init__(self, body: bytes = b'{"data": {}}', status: int = 200) -> None:
        self._body = body
        self.status = status
        self.headers: Dict[str, str] = {}

    async def __aenter__(self) -> "_AsyncResponse":
        return self

    async def __aexit__(self, *args: Any) -> bool:
        return False

    async def read(self) -> bytes:
        return self._body


def test_sync_request_uses_request_url_as_referer() -> None:
    """REST requests send a non-root Referer matching the request URL."""
    request_obj = Request()
    response = _mock_response()
    url = f"{TINY_API_URL}/releases"

    with patch("requests.request", return_value=response) as request_mock:
        request_obj._request_wrapper("GET", url, params={"ids": "1"})

    headers = request_mock.call_args.kwargs["headers"]
    assert headers["Referer"] == url
    assert headers["Referer"] != "https://zvuk.com/"


def test_sync_graphql_uses_endpoint_url_as_referer() -> None:
    """GraphQL requests send the GraphQL endpoint URL as Referer."""
    request_obj = Request()
    response = _mock_response()

    with patch("requests.request", return_value=response) as request_mock:
        request_obj.graphql("query Test { __typename }")

    headers = request_mock.call_args.kwargs["headers"]
    assert headers["Referer"] == API_URL


def test_sync_request_keeps_explicit_referer() -> None:
    """A caller-provided Referer is preserved."""
    request_obj = Request()
    response = _mock_response()
    url = f"{TINY_API_URL}/lyrics"

    with patch("requests.request", return_value=response) as request_mock:
        request_obj._request_wrapper("GET", url, headers={"Referer": "https://zvuk.com/search"})

    headers = request_mock.call_args.kwargs["headers"]
    assert headers["Referer"] == "https://zvuk.com/search"


def test_anonymous_token_uses_profile_url_as_referer() -> None:
    """get_anonymous_token sends the profile endpoint URL as Referer."""
    response = MagicMock()
    response.json.return_value = {"result": {"token": "anon-token"}}

    with patch("zvuk_music.client.requests.get", return_value=response) as get_mock:
        assert Client.get_anonymous_token() == "anon-token"

    headers = get_mock.call_args.kwargs["headers"]
    assert headers["Referer"] == f"{TINY_API_URL}/profile"


@pytest.mark.asyncio
async def test_async_request_uses_request_url_as_referer() -> None:
    """Async REST requests send a non-root Referer matching the request URL."""
    request_obj = AsyncRequest()
    url = f"{TINY_API_URL}/lyrics"

    with patch("aiohttp.request", return_value=_AsyncResponse()) as request_mock:
        await request_obj._request_wrapper("GET", url)

    headers = request_mock.call_args.kwargs["headers"]
    assert headers["Referer"] == url
    assert headers["Referer"] != "https://zvuk.com/"


@pytest.mark.asyncio
async def test_async_graphql_uses_endpoint_url_as_referer() -> None:
    """Async GraphQL requests send the GraphQL endpoint URL as Referer."""
    request_obj = AsyncRequest()

    with patch("aiohttp.request", return_value=_AsyncResponse()) as request_mock:
        await request_obj.graphql("query Test { __typename }")

    headers = request_mock.call_args.kwargs["headers"]
    assert headers["Referer"] == API_URL
