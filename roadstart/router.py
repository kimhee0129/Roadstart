"""OpenRouter transport. Only the selected tool metadata and feedback enter the prompt."""

import json
import math

import httpx

from .config import CHAT_MODEL, EMBED_MODEL, api_key
from .db import now


class ProviderError(RuntimeError):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class Router:
    def __init__(self, database, *, key=None, transport=None):
        self.db = database
        self.key = api_key() if key is None else key
        settings = database.settings()
        self.chat_model = CHAT_MODEL
        self.embed_model = settings.get("embed_model", EMBED_MODEL)
        self.transport = transport

    def request(self, path, payload, operation):
        try:
            with httpx.Client(
                base_url="https://openrouter.ai/api/v1/",
                timeout=40,
                transport=self.transport,
            ) as client:
                response = client.post(
                    path,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self.key}",
                        "X-Title": "Roadstart",
                    },
                )
                response.raise_for_status()
                result = response.json()
            if not isinstance(result, dict) or result.get("error"):
                raise ValueError("provider error")
            usage = result.get("usage") or {}
            with self.db.connect() as db:
                db.execute(
                    "INSERT INTO usage(model,operation,tokens,cost,created) VALUES (?,?,?,?,?)",
                    (
                        payload["model"],
                        operation,
                        usage.get("total_tokens", 0),
                        usage.get("cost"),
                        now(),
                    ),
                )
            return result
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            raise ProviderError(f"OpenRouter HTTP {status}", status) from None
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ProviderError(
                f"OpenRouter 응답 오류 ({type(exc).__name__})"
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
                "OpenRouter가 유효한 JSON 객체를 반환하지 않았습니다."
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
            vectors = [r["embedding"] for r in rows]
            if not vectors or any(
                not v
                or len(v) != len(vectors[0])
                or not all(math.isfinite(x) for x in v)
                for v in vectors
            ):
                raise ValueError
            return vectors
        except (KeyError, TypeError, ValueError):
            raise ProviderError(
                "OpenRouter 임베딩 응답 형식을 확인해 주세요."
            ) from None
