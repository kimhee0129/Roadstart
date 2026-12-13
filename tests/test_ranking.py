import pytest
from stub_router import StubRouter
from test_roadstart import client, seed
from test_tasks import call

from roadstart.db import Database


@pytest.mark.parametrize("bad_blob", [b"corrupt", bytes(8), b"\x00\x00\x80\x3f"])
def test_legacy_embeddings_can_be_recovered(tmp_path, bad_blob):
    db = Database(tmp_path / "cache.db")
    cl = client(db)
    seed(db, "alpha")
    call(cl, "recommend", "alpha", "--session", "first")
    with db.connect() as c:
        c.execute("UPDATE vectors SET vector=?", (bad_blob,))
    result = call(cl, "recommend", "alpha", "--session", "second")
    assert result["ranking"][0]["id"] == "mcp:alpha"
    assert db.rows("SELECT vector FROM vectors")[0]["vector"] != bad_blob


def test_consolidation_visible_even_after_many_evaluations(tmp_path):
    class Recorder(StubRouter):
        def chat(self, instruction, data, operation):
            if operation == "consolidate":
                return {"summary": "Aggregated expert guidance"}
            assert data["candidates"][0]["experience"][0]["scope"] == "summary"
            return {"ranking": []}

        def embed(self, texts):
            if texts != ["alpha"]:
                assert "Aggregated expert guidance" in texts[0]
            return super().embed(texts)

    db = Database(tmp_path / "many.db")
    cl = client(db, Recorder)
    seed(db, "alpha")
    for n in range(12):
        call(
            cl,
            "evaluate",
            "mcp:alpha",
            "test",
            "--context",
            "alpha",
            "--guidance",
            "test result",
            "--task",
            str(n),
            "--session",
            "first",
        )
    call(cl, "consolidate")
    call(cl, "recommend", "alpha", "--session", "second")


class Reviewer(StubRouter):
    def chat(self, instruction, data, operation):
        assert operation == "recommend"
        return {
            "ranking": [
                {
                    "id": "mcp:beta",
                    "reason": "Test local exports",
                    "confidence": 47,
                    "preference_effect": "Offline export preferred",
                },
                {"id": "mcp:alpha", "reason": "Check files", "confidence": 100},
            ],
            "trial_id": "mcp:alpha",
            "discovery_query": "offline export",
        }


def test_traces_have_independent_ranks_and_thresholds(tmp_path):
    db = Database(tmp_path / "ranking.db")
    cl = client(db, Reviewer)
    seed(db, "alpha", "beta")
    session = ["--session", "chat"]
    call(
        cl,
        "evaluate",
        "mcp:beta",
        "Offline export",
        "--context",
        "file format",
        "--scope",
        "preference",
        "--author",
        "user",
        "--original",
        "비공개",
        *session,
    )
    for n in range(4):
        if n:
            for context in ("export", "edited"):
                call(
                    cl,
                    "evaluate",
                    "mcp:beta",
                    "Observed",
                    "--context",
                    context,
                    "--task",
                    str(n),
                    *session,
                )
        result = call(cl, "recommend", "alpha", "--task", "check", *session)
        beta, alpha = result["ranking"]
        assert beta["confidence"] == (47 if n == 3 else None)
        assert beta["evaluation_count"] == n
        assert beta["preference_effect"] == "Offline export preferred"
        assert not beta["trial"]
        assert alpha["trial"] and alpha["is_new"] and alpha["confidence"] is None
        trace = result["trace"]
        assert trace["discover"] == (n == 3)
        assert trace["discovery_query"] == ("offline export" if n == 3 else "")
        first = trace["candidates"][0]
        assert (
            first["keyword_rank"] == first["vector_rank"] == first["fusion_rank"] == 1
        )
        assert first["final_rank"] == 2
        assert first["vector_score"] == 1
        assert "비공개" not in str(result)
        assert call(cl, "session", "chat")["recommendations"][0]["trace"] == trace


@pytest.mark.parametrize("bad_score", [-1, 120, True, "90%", None])
def test_invalid_confidence_never_becomes_a_score(tmp_path, bad_score):
    from roadstart.advisor import _confidence
    from roadstart.router import ProviderError

    with pytest.raises(ProviderError):
        _confidence({"confidence": bad_score}, 3)


def test_no_candidates_and_missing_capability_are_actionable(tmp_path):
    db = Database(tmp_path / "empty.db")
    cl = client(db, StubRouter)
    opts = ["--session", "chat"]
    result = call(cl, "recommend", "test", *opts)
    assert result["trace"]["discover"] and not result["trace"]["candidates"]
    seed(db, "alpha")

    class Weak(Reviewer):
        def chat(self, instruction, data, operation):
            return {
                **super().chat(instruction, data, operation),
                "missing_capability": True,
            }

    result = call(client(db, Weak), "recommend", "export", *opts)
    assert result["trace"]["discover"] and result["ranking"]
