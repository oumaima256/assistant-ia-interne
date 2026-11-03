from fastapi import FastAPI
from pydantic import BaseModel
from app.orchestrator import router_graph

app = FastAPI(title="Assistant IA Backend")


class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(payload: Question):
    return router_graph.ask(payload.question)