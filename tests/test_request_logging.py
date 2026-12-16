"""Tests for safe debug logging in the HTTP request layer."""

import logging
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest

from zvuk_music.exceptions import BotDetectedError, GraphQLError, ZvukMusicError
from zvuk_music.utils.request import Request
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


def test_sync_request_logs_safe_summary_without_query_or_token(caplog) -> None:
    """Request/response logs include method, path, status, duration, but no secrets."""
    caplog.set_level(logging.DEBUG, logger="zvuk_music.utils.request")
    request_obj = Request()
    response = _mock_response()
    url = "https://zvuk.com/api/tiny/lyrics?token=secret-query"

    with patch("requests.request", return_value=response):
        request_obj._request_wrapper("GET", url, headers={"X-Auth-Token": "secret-token"})

    assert "GET https://zvuk.com/api/tiny/lyrics" in caplog.text
    assert "HTTP 200" in caplog.text
    assert "ms" in caplog.text
    assert "secret-token" not in caplog.text
    assert "secret-query" not in caplog.text


@pytest.mark.asyncio
async def test_async_request_logs_safe_summary_without_query_or_token(caplog) -> None:
    """Async request logs include method, path, status, duration, but no secrets."""
    caplog.set_level(logging.DEBUG, logger="zvuk_music.utils.request_async")
    request_obj = AsyncRequest()
    url = "https://zvuk.com/api/tiny/profile?token=secret-query"

    with patch("aiohttp.request", return_value=_AsyncResponse()):
        await request_obj._request_wrapper("GET", url, headers={"X-Auth-Token": "secret-token"})

    assert "GET https://zvuk.com/api/tiny/profile" in caplog.text
    assert "HTTP 200" in caplog.text
    assert "secret-token" not in caplog.text
    assert "secret-query" not in caplog.text


def test_anti_bot_logs_status_and_request_id_without_body_or_token(caplog) -> None:
    """A ServicePipe 418 logs diagnostics without HTML body or credentials."""
    caplog.set_level(logging.DEBUG, logger="zvuk_music.utils.request")
    request_obj = Request()
    response = _mock_response(
        body=b"<html><body>ServicePipe forbidden secret-body</body></html>", status=418
    )
    response.headers = {"x-sp-crid": "abc:1"}

    with (
        patch("requests.request", return_value=response),
        pytest.raises(BotDetectedError),
    ):
        request_obj._request_wrapper(
            "GET",
            "https://zvuk.com/api/tiny/releases?ids=1",
            headers={"X-Auth-Token": "secret-token"},
        )

    assert "anti-bot" in caplog.text
    assert "HTTP 418" in caplog.text
    assert "x-sp-crid=abc:1" in caplog.text
    assert "https://zvuk.com/api/tiny/releases" in caplog.text
    assert "secret-body" not in caplog.text
    assert "<html" not in caplog.text
    assert "secret-token" not in caplog.text


def test_graphql_logs_operation_name_and_errors(caplog) -> None:
    """GraphQL failures log the operation name and error messages."""
    caplog.set_level(logging.DEBUG, logger="zvuk_music.utils.request")
    request_obj = Request()
    response = _mock_response(body=b'{"data": null, "errors": [{"message": "bad operation"}]}')

    with (
        patch("requests.request", return_value=response),
        pytest.raises(GraphQLError, match="bad operation"),
    ):
        request_obj.graphql("query getTracks { __typename }", operation_name="getTracks")

    assert "Zvuk GraphQL request: getTracks" in caplog.text
    assert "getTracks returned errors" in caplog.text
    assert "bad operation" in caplog.text


@pytest.mark.asyncio
async def test_async_graphql_logs_operation_name(caplog) -> None:
    """Async GraphQL requests log their operation name."""
    caplog.set_level(logging.DEBUG, logger="zvuk_music.utils.request_async")
    request_obj = AsyncRequest()

    with patch("aiohttp.request", return_value=_AsyncResponse()):
        await request_obj.graphql("query getStream { __typename }", operation_name="getStream")

    assert "Zvuk GraphQL request: getStream" in caplog.text


def test_invalid_utf8_response_does_not_log_body(caplog) -> None:
    """Invalid UTF-8 responses log only their size, never the raw body."""
    caplog.set_level(logging.DEBUG, logger="zvuk_music.utils.request")
    request_obj = Request()

    with pytest.raises(ZvukMusicError):
        request_obj._parse(b"\xff\xfe secret-body \xff")

    assert "secret-body" not in caplog.text
    assert "Invalid UTF-8 response" in caplog.text
