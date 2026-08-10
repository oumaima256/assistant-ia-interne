from fastapi import FastAPI
from pydantic import BaseModel
from rag_core import graph

app = FastAPI(title="RAG Backend")


#test new branch

class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(payload: Question):
    state_final = graph.invoke({
        "question": payload.question,
        "type_question": "",
        "docs_pertinents": [],
        "resultats": [],
        "contexte": "",
        "reponse": "",
    })

    return {
        "reponse": state_final["reponse"],
        "type_question": state_final["type_question"],
        "documents_selectionnes": state_final["docs_pertinents"],
        "nombre_chunks": len(state_final["resultats"]),
        "chunks": [
            {
                "source": doc.metadata.get("source", "inconnue"),
                "extrait": doc.page_content[:300]
            }
            for doc in state_final["resultats"]
        ]
    }