"""Deterministic model replies for API and dashboard integration tests."""

from roadstart.router import Router


class StubRouter(Router):
    def __init__(self, db):
        super().__init__(db, key="test")

    def embed(self, texts):
        return [[1, 0] for _ in texts]

    def chat(self, instruction, data, operation):
        if operation == "cli":
            return {"description": data["name"], "capabilities": []}
        query = data["task"].casefold()
        ranking = []
        for c in data["candidates"]:
            notes = " ".join(
                n["context"] + " " + n["feedback"] for n in c["experience"]
            )
            if c["name"].casefold() in query or query in notes.casefold().split():
                ranking.append({"id": c["id"], "reason": "matches the task"})
        return {"ranking": ranking}
