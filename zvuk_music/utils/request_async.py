####################################################
# THIS IS AUTO GENERATED COPY. DON'T EDIT BY HANDS #
####################################################

"""HTTP client for Zvuk Music API.

Note (RU): HTTP клиент для Zvuk Music API.
"""

import asyncio
import json
import keyword
import logging
import re
import time
from typing import TYPE_CHECKING, Any, Dict, Optional, Union
from urllib.parse import urlsplit

import aiofiles
import aiohttp

from zvuk_music.exceptions import (
    BadRequestError,
    BotDetectedError,
    GraphQLError,
    NetworkError,
    NotFoundError,
    RateLimitError,
    TimedOutError,
    UnauthorizedError,
    ZvukMusicError,
)
from zvuk_music.utils.response import Response
from zvuk_music.utils.throttler import Throttler

if TYPE_CHECKING:
    from zvuk_music.base import ClientType, JSONType

API_URL = "https://zvuk.com/api/v1/graphql"
TINY_API_URL = "https://zvuk.com/api/tiny"
DEFAULT_USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
DEFAULT_TIMEOUT = 10.0
DEFAULT_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Origin": "https://zvuk.com",
}

_reserved_names = list(keyword.kwlist) + ["ClientType", "client"]

logging.getLogger("urllib3").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


class _DefaultTimeout:
    """Stub for setting default timeout.

    Note (RU): Заглушка для установки времени ожидания по умолчанию.
    """

    pass


default_timeout = _DefaultTimeout()
TimeoutType = Union[int, float, _DefaultTimeout]


def _safe_url_for_log(url: object) -> str:
    """Return a URL without query or fragment for safe debug logging."""
    raw = str(url)
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return raw.split("?", 1)[0].split("#", 1)[0]
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    return raw.split("?", 1)[0].split("#", 1)[0]


class Request:
    """Helper class for making HTTP requests.

    Provides methods for making POST and GET requests,
    GraphQL queries, and file downloads.

    Args:
        client: Zvuk Music client.
        headers: Headers sent with every request.
        proxy_url: Proxy server URL.
        timeout: Default request timeout.

    Note (RU): Вспомогательный класс для выполнения HTTP запросов.
    """

    def __init__(
        self,
        client: Optional["ClientType"] = None,
        headers: Optional[Dict[str, str]] = None,
        proxy_url: Optional[str] = None,
        timeout: "TimeoutType" = default_timeout,
        throttler: Optional["Throttler"] = None,
    ) -> None:
        self.headers = DEFAULT_HEADERS.copy()
        if headers:
            self.headers.update(headers)
        self.headers.setdefault("Content-Type", "application/json")

        self._timeout = DEFAULT_TIMEOUT
        self.set_timeout(timeout)

        self.client: Optional["ClientType"] = None
        if client:
            self.set_and_return_client(client)

        # aiohttp
        self.proxy_url = proxy_url

        # requests
        self.proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

        self._user_agent = DEFAULT_USER_AGENT
        self._throttler = throttler

    def set_timeout(self, timeout: Union[int, float, object] = default_timeout) -> None:
        """Set timeout for all requests.

        Args:
            timeout: Server response timeout in seconds.

        Note (RU): Устанавливает время ожидания для всех запросов.
        """
        if isinstance(timeout, _DefaultTimeout):
            self._timeout = DEFAULT_TIMEOUT
        else:
            self._timeout = float(timeout)  # type: ignore[arg-type]

    def set_user_agent(self, user_agent: str) -> None:
        """Set User-Agent for all requests.

        Args:
            user_agent: User-Agent string.

        Note (RU): Устанавливает User-Agent для всех запросов.
        """
        self._user_agent = user_agent

    def set_authorization(self, token: str) -> None:
        """Add authorization header to every request.

        Args:
            token: X-Auth-Token authorization token.

        Note (RU): Добавляет заголовок авторизации для каждого запроса.
        """
        self.headers["X-Auth-Token"] = token

    def set_and_return_client(self, client: "ClientType") -> "ClientType":
        """Accept a client and assign it to the current object.

        Adds authorization header if token is present.

        Args:
            client: Zvuk Music client.

        Returns:
            Zvuk Music client.

        Note (RU): Принимает клиент и присваивает его текущему объекту.
        """
        self.client = client

        if self.client and getattr(self.client, "token", None):
            self.set_authorization(self.client.token)

        return self.client

    @staticmethod
    def _convert_camel_to_snake(text: str) -> str:
        """Convert CamelCase to snake_case.

        Args:
            text: Variable name in CamelCase.

        Returns:
            Variable name in snake_case.

        Note (RU): Конвертация CamelCase в snake_case.
        """
        s = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", text)
        return re.sub("([a-z0-9])([A-Z])", r"\1_\2", s).lower()

    @staticmethod
    def _object_hook(obj: "JSONType") -> "JSONType":
        """Normalize variable names from the API.

        Converts CamelCase to snake_case, handles Python reserved words.

        Args:
            obj: Data dictionary from API.

        Returns:
            Dictionary with normalized keys.

        Note (RU): Нормализация имён переменных пришедших с API.
        """
        if not isinstance(obj, dict):
            return obj

        cleaned_object: Dict[str, "JSONType"] = {}
        for key, value in obj.items():
            key = Request._convert_camel_to_snake(key.replace("-", "_"))
            key = key.lower()

            if key in _reserved_names:
                key += "_"

            if len(key) and key[0].isdigit():
                key = "_" + key

            cleaned_object[key] = value

        return cleaned_object

    def _parse(self, json_data: bytes) -> Optional[Response]:
        """Parse API response.

        Args:
            json_data: API response in bytes.

        Returns:
            Response object.

        Raises:
            ZvukMusicError: On parsing error.
            BotDetectedError: On bot protection detection.

        Note (RU): Разбор ответа от API.
        """
        try:
            decoded_s = json_data.decode("UTF-8")

            # Check for bot protection
            if "bot activity" in decoded_s.lower() or "<html" in decoded_s.lower()[:100]:
                raise BotDetectedError(
                    "API detected bot activity. Try using a different User-Agent."
                )

            data = json.loads(decoded_s, object_hook=Request._object_hook)

        except UnicodeDecodeError as e:
            logger.debug("Logging raw invalid UTF-8 response:\n%r", json_data)
            raise ZvukMusicError("Server response could not be decoded using UTF-8") from e
        except json.JSONDecodeError as e:
            # Check HTML response (bot protection)
            if b"<html" in json_data[:100].lower():
                raise BotDetectedError(
                    "API returned HTML instead of JSON. Bot protection detected."
                ) from e
            raise ZvukMusicError("Invalid server response (not JSON)") from e

        return Response.de_json(data, self.client)

    async def _request_wrapper(self, *args: Any, **kwargs: Any) -> bytes:
        """Wrapper around the requests library.

        Adds necessary headers, handles status codes,
        monitors timeout, raises appropriate exceptions.

        Args:
            *args: Arguments for aiohttp.request.
            **kwargs: Keyword arguments for aiohttp.request.

        Returns:
            Response body in bytes.

        Raises:
            TimedOutError: On timeout.
            UnauthorizedError: On invalid token.
            BadRequestError: On bad request.
            NotFoundError: On missing resource.
            RateLimitError: On rate limit exceeded (HTTP 429).
            NetworkError: On network issues.

        Note (RU): Обёртка над запросом библиотеки requests.
        """
        if self._throttler is not None:
            await self._throttler.async_acquire()

        if "headers" not in kwargs:
            kwargs["headers"] = {}

        kwargs["headers"]["User-Agent"] = self._user_agent
        kwargs["headers"].update(self.headers)

        # ServicePipe rejects the root site URL as Referer on REST endpoints;
        # use the request URL itself, mirroring browser navigation.
        request_url = args[1] if len(args) > 1 else kwargs.get("url")
        if isinstance(request_url, str) and request_url:
            kwargs["headers"].setdefault("Referer", request_url)

        method = str(args[0]) if args else "GET"
        safe_url = _safe_url_for_log(request_url) if request_url is not None else "<unknown>"
        logger.debug("Zvuk API request: %s %s", method, safe_url)
        started = time.monotonic()

        if kwargs.get("timeout") is default_timeout or kwargs.get("timeout") is None:
            kwargs["timeout"] = aiohttp.ClientTimeout(total=self._timeout)
        else:
            kwargs["timeout"] = aiohttp.ClientTimeout(total=kwargs["timeout"])

        try:
            async with aiohttp.request(*args, **kwargs) as _resp:
                resp = _resp
                content = await resp.read()
        except asyncio.TimeoutError as e:
            logger.debug(
                "Zvuk API request timed out after %.0f ms: %s %s",
                (time.monotonic() - started) * 1000,
                method,
                safe_url,
            )
            raise TimedOutError("Request timed out") from e
        except aiohttp.ClientError as e:
            logger.debug(
                "Zvuk API request failed after %.0f ms: %s %s: %s",
                (time.monotonic() - started) * 1000,
                method,
                safe_url,
                e,
            )
            raise NetworkError(str(e)) from e

        elapsed_ms = (time.monotonic() - started) * 1000
        logger.debug(
            "Zvuk API response: %s %s -> HTTP %s in %.0f ms (%d bytes)",
            method,
            safe_url,
            resp.status,
            elapsed_ms,
            len(content),
        )

        if 200 <= resp.status <= 299:
            return bytes(content)

        # Anti-bot protection (ServicePipe) answers with HTTP 418 and an HTML
        # challenge page instead of a JSON error.
        is_html = b"<html" in bytes(content[:200]).lower()
        if resp.status == 418 or (is_html and resp.status != 404):
            referer = kwargs["headers"].get("Referer")
            logger.debug(
                "Zvuk anti-bot response: HTTP %s for %s %s (x-sp-crid=%s, referer=%s)",
                resp.status,
                method,
                safe_url,
                resp.headers.get("x-sp-crid", "n/a"),
                _safe_url_for_log(referer) if referer else "-",
            )
            raise BotDetectedError(
                f"Request blocked by Zvuk anti-bot protection (HTTP {resp.status})"
            )

        message = "Unknown error"
        try:
            parse = self._parse(content)
            if parse:
                message = parse.get_error()
        except ZvukMusicError:
            message = "Unknown HTTPError"

        if resp.status in (401, 403):
            raise UnauthorizedError(message)
        if resp.status == 400:
            raise BadRequestError(message)
        if resp.status == 404:
            raise NotFoundError(message)
        if resp.status == 429:
            retry_after = None
            if "retry-after" in resp.headers:
                try:
                    retry_after = int(resp.headers["retry-after"])
                except (ValueError, TypeError):
                    pass
            raise RateLimitError(message, retry_after=retry_after)
        if resp.status in (409, 413):
            raise NetworkError(message)
        if resp.status == 502:
            raise NetworkError("Bad Gateway")

        raise NetworkError(f"{message} ({resp.status}): {bytes(content[:200])!r}")

    async def graphql(
        self,
        query: str,
        operation_name: Optional[str] = None,
        variables: Optional[Dict[str, Any]] = None,
        timeout: "TimeoutType" = default_timeout,
    ) -> Dict[str, Any]:
        """Execute a GraphQL query.

        Args:
            query: GraphQL query.
            operation_name: Operation name (optional).
            variables: Query variables.
            timeout: Request timeout.

        Returns:
            Response data.

        Raises:
            GraphQLError: On GraphQL error.

        Note (RU): Выполнение GraphQL запроса.
        """
        payload: Dict[str, Any] = {"query": query}

        if operation_name:
            payload["operationName"] = operation_name

        if variables:
            payload["variables"] = variables

        operation_label = operation_name or "<anonymous>"
        logger.debug(
            "Zvuk GraphQL request: %s (%d chars, variables=%s)",
            operation_label,
            len(query),
            list(variables) if variables else [],
        )

        result = await self._request_wrapper(
            "POST",
            API_URL,
            json=payload,
            proxy=self.proxy_url,
            timeout=timeout,
        )

        response = self._parse(result)

        if response and response.has_errors():
            logger.debug(
                "Zvuk GraphQL %s returned errors: %s",
                operation_label,
                response.errors,
            )
            raise GraphQLError(
                "GraphQL request failed",
                errors=response.errors,
            )

        if response:
            return response.get_result() or {}

        return {}

    async def get(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        timeout: "TimeoutType" = default_timeout,
        **kwargs: Any,
    ) -> Optional[Dict[str, Any]]:
        """Send a GET request.

        Args:
            url: Request URL.
            params: GET parameters.
            timeout: Request timeout.
            **kwargs: Additional arguments for requests.

        Returns:
            Response data.

        Note (RU): Отправка GET запроса.
        """
        result = await self._request_wrapper(
            "GET",
            url,
            params=params,
            proxy=self.proxy_url,
            timeout=timeout,
            **kwargs,
        )
        response = self._parse(result)
        if response:
            data = response.get_result()
            # Tiny API returns {"result": {...}}
            if isinstance(data, dict) and "result" in data:
                inner: Optional[Dict[str, Any]] = data["result"]
                return inner
            return data

        return None

    async def post(
        self,
        url: str,
        data: Optional[Dict[str, Any]] = None,
        timeout: "TimeoutType" = default_timeout,
        **kwargs: Any,
    ) -> Optional[Dict[str, Any]]:
        """Send a POST request.

        Args:
            url: Request URL.
            data: POST request body.
            timeout: Request timeout.
            **kwargs: Additional arguments for requests.

        Returns:
            Response data.

        Note (RU): Отправка POST запроса.
        """
        result = await self._request_wrapper(
            "POST",
            url,
            json=data,
            proxy=self.proxy_url,
            timeout=timeout,
            **kwargs,
        )
        response = self._parse(result)
        if response:
            return response.get_result()

        return None

    async def retrieve(
        self,
        url: str,
        timeout: "TimeoutType" = default_timeout,
        **kwargs: Any,
    ) -> bytes:
        """GET request returning raw data.

        Args:
            url: Request URL.
            timeout: Request timeout.
            **kwargs: Additional arguments for requests.

        Returns:
            Response body in bytes.

        Note (RU): GET запрос и получение сырых данных.
        """
        return await self._request_wrapper(
            "GET",
            url,
            proxy=self.proxy_url,
            timeout=timeout,
            **kwargs,
        )

    async def download(
        self,
        url: str,
        filename: str,
        timeout: "TimeoutType" = default_timeout,
        **kwargs: Any,
    ) -> None:
        """Download a file.

        Args:
            url: Download URL.
            filename: File save path.
            timeout: Request timeout.
            **kwargs: Additional arguments for requests.

        Note (RU): Скачивание файла.
        """
        result = await self.retrieve(url, timeout=timeout, **kwargs)
        async with aiofiles.open(filename, "wb") as f:
            await f.write(result)
