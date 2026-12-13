from stub_router import StubRouter
from test_roadstart import client, seed

from roadstart.db import Database
from roadstart.router import ProviderHTTPError


def test_dashboard_locale_is_request_scoped(tmp_path):
    class Busy(StubRouter):
        def chat(self, instruction, data, operation):
            raise ProviderHTTPError(429, 13)

    db = Database(tmp_path / "messages.sqlite")
    seed(db, "demo")
    cl = client(db, Busy)
    en = {"Accept-Language": "en-US,en;q=0.8"}
    for headers, wait, missing in [
        (en, "Retry in 13 seconds", "Item not found."),
        ({"Accept-Language": "ko"}, "13초 후", "항목을 찾을 수 없습니다."),
    ]:
        result = cl.post("/api/categorize", json={}, headers=headers)
        assert result.status_code == 429
        assert wait in result.json()["detail"]
        assert (
            cl.get("/api/catalog/missing", headers=headers).json()["detail"] == missing
        )
    error = cl.post("/api/catalog/cli", json={"name": "missing --flag"}, headers=en)
    assert "without arguments" in error.json()["detail"]
    assert (
        "embedding model"
        in cl.patch("/api/settings", json={"embed_model": ""}, headers=en).json()[
            "detail"
        ]
    )
