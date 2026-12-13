"""OpenRouter transport. Only the selected tool metadata and feedback enter the prompt."""

import json
import logging
import math
import random
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import UTC, datetime
from decimal import Decimal
from email.utils import parsedate_to_datetime

import httpx

from .billing import record_usage
from .config import CHAT_MODEL, api_key, embedding_model
from .messages import tr


class ProviderError(RuntimeError):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class ProviderHTTPError(ProviderError):
    def __init__(self, status, retry_after=None):
        message = f"OpenRouter HTTP {status}"
        if status == 429:
            message += tr(" · 요청 한도에 도달했습니다.", " · Rate limit reached.")
        if retry_after is not None:
            message += tr(
                f" {math.ceil(retry_after)}초 후 다시 시도해 주세요.",
                f" Retry in {math.ceil(retry_after)} seconds.",
            )
        super().__init__(message, status)


def retry_after_seconds(value):
    if not value:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


class Router:
    def __init__(self, database, *, key=None, transport=None):
        self.db = database
        self.key = api_key() if key is None else key
        settings = database.settings()
        self.chat_model = CHAT_MODEL
        self.embed_model = embedding_model(settings)
        self.transport = transport

    def request(self, path, payload, operation):
        if not self.key or not self.key.strip():
            raise ProviderError(
                tr(
                    "설정에서 OpenRouter API 키를 연결해 주세요.",
                    "Add an OpenRouter API key in Settings.",
                ),
                status=503,
            )
        try:
            with httpx.Client(
                base_url="https://openrouter.ai/api/v1/",
                timeout=httpx.Timeout(
                    {"recommend": 75, "categorize": 120, "consolidate": 120}.get(
                        operation, 40
                    ),
                    connect=8,
                ),
                transport=self.transport,
            ) as client:
                for attempt in range(3):
                    delay = 2 ** (attempt + 1) + random.random()
                    try:
                        response = client.post(
                            path,
                            json=payload,
                            headers={
                                "Authorization": f"Bearer {self.key}",
                                "X-Title": "Roadstart",
                            },
                        )
                    except httpx.TimeoutException as exc:
                        if isinstance(exc, (httpx.ReadTimeout, httpx.WriteTimeout)):
                            record_usage(
                                self.db, payload["model"], operation, {}, uncertain=True
                            )
                        if attempt >= 1:
                            raise ProviderError(
                                tr(
                                    "OpenRouter 응답 시간이 초과됐습니다. 잠시 후 다시 시도해 주세요.",
                                    "OpenRouter timed out. Try again shortly.",
                                ),
                                504,
                            ) from None
                    else:
                        status = response.status_code
                        if response.is_success:
                            try:
                                result = response.json(parse_float=Decimal)
                                if not isinstance(result, dict):
                                    raise TypeError("invalid response")
                            except (ValueError, TypeError):
                                record_usage(
                                    self.db,
                                    payload["model"],
                                    operation,
                                    {},
                                    uncertain=True,
                                )
                                raise
                            error = result.get("error")
                            if not error or result.get("usage"):
                                record_usage(
                                    self.db, payload["model"], operation, result
                                )
                            if not error:
                                return result
                            status = (
                                error.get("code") if isinstance(error, dict) else None
                            )
                            if not isinstance(status, int) or not 400 <= status <= 599:
                                raise ProviderError(
                                    tr(
                                        "OpenRouter가 요청 처리 중 오류를 반환했습니다.",
                                        "OpenRouter could not process the request.",
                                    )
                                )
                        retry_after = retry_after_seconds(
                            response.headers.get("retry-after")
                        )
                        if (
                            status not in (429, 503)
                            or attempt == 2
                            or (retry_after is not None and retry_after > 60)
                        ):
                            raise ProviderHTTPError(status, retry_after)
                        if retry_after is not None:
                            delay = max(delay, retry_after)
                    logging.getLogger("uvicorn.error").info(
                        "OpenRouter %s: retrying %s in %.1fs (attempt %d of 3)",
                        operation,
                        payload["model"],
                        delay,
                        attempt + 2,
                    )
                    time.sleep(delay)
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ProviderError(
                tr(
                    f"OpenRouter 응답 오류 ({type(exc).__name__})",
                    f"OpenRouter response error ({type(exc).__name__})",
                )
            ) from None

    def key_spend(self):
        if not self.key:
            return None
        try:
            with httpx.Client(timeout=8, transport=self.transport) as client:
                response = client.get(
                    "https://openrouter.ai/api/v1/key",
                    headers={"Authorization": f"Bearer {self.key}"},
                )
                response.raise_for_status()
                data = response.json(parse_float=Decimal)["data"]
            credit, upstream = (
                Decimal(str(data["usage"])),
                Decimal(str(data["byok_usage"])),
            )
            return {
                "credit_usd": format(credit, "f"),
                "byok_usd": format(upstream, "f"),
                "total_usd": format(credit + upstream, "f"),
            }
        except (httpx.HTTPError, ValueError, TypeError, KeyError, ArithmeticError):
            raise ProviderError(
                tr(
                    "OpenRouter에서 이 키의 누적 비용을 조회할 수 없습니다.",
                    "Could not retrieve spending for this OpenRouter key.",
                )
            ) from None

    def chat(self, instruction, data, operation):
        result = self.request(
            "chat/completions",
            {
                "model": self.chat_model,
                "temperature": 0,
                "reasoning": {"effort": "low"},
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": instruction},
                    {
                        "role": "user",
                        "content": json.dumps(
                            data, ensure_ascii=False, separators=(",", ":")
                        ),
                    },
                ],
            },
            operation,
        )
        try:
            answer = json.loads(result["choices"][0]["message"]["content"])
            if not isinstance(answer, dict):
                raise TypeError
            return answer
        except (IndexError, KeyError, TypeError, ValueError):
            raise ProviderError(
                tr(
                    "OpenRouter가 유효한 JSON 객체를 반환하지 않았습니다.",
                    "OpenRouter returned an invalid JSON object.",
                )
            ) from None

    def embed(self, texts):
        result = self.request(
            "embeddings",
            {"model": self.embed_model, "input": texts, "encoding_format": "float"},
            "embedding",
        )
        try:
            rows = sorted(result["data"], key=lambda row: row["index"])
            if [r["index"] for r in rows] != list(range(len(texts))):
                raise ValueError
            vectors = [[float(x) for x in r["embedding"]] for r in rows]
            if not vectors or any(
                not v
                or not any(v)
                or len(v) != len(vectors[0])
                or not all(math.isfinite(x) for x in v)
                for v in vectors
            ):
                raise ValueError
            return vectors
        except (KeyError, TypeError, ValueError):
            raise ProviderError(
                tr(
                    "OpenRouter 임베딩 응답 형식을 확인해 주세요.",
                    "OpenRouter returned invalid embeddings.",
                )
            ) from None

    def embed_documents(self, texts):
        """Yield ordered chunks so a later provider failure preserves indexed work."""
        for start in range(0, len(texts), 32):
            batch = texts[start : start + 32]
            try:
                vectors = self.embed(batch)
            except ProviderHTTPError as exc:
                if len(batch) == 1 or exc.status not in (400, 404, 413):
                    raise
                # Some routes accept one document only. Verify that route before fan-out.
                yield start, self.embed(batch[:1])
                with ThreadPoolExecutor(max_workers=4) as pool:
                    for offset in range(start + 1, len(texts), 4):
                        group = texts[offset : offset + 4]
                        futures = [
                            pool.submit(copy_context().run, self.embed, [t])
                            for t in group
                        ]
                        yield offset, [future.result()[0] for future in futures]
                return
            yield start, vectors
