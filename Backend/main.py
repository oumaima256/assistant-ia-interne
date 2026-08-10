from fastapi import FastAPI
from pydantic import BaseModel
from rag_core import llm, vectorstore, CATALOGUE_RESUMES, repondre

app = FastAPI(title="RAG Backend")


#test new branch

class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}




@app.post("/ask")
def ask(payload: Question):
    reponse, resultats, type_question, docs_pertinents = repondre(
        llm, vectorstore, payload.question, CATALOGUE_RESUMES
    )

    return {
        "reponse": reponse,
        "type_question": type_question,
        "documents_selectionnes": docs_pertinents,
        "nombre_chunks": len(resultats),
        "chunks": [
            {
                "source": doc.metadata.get("source", "inconnue"),
                "extrait": doc.page_content[:300]
            }
            for doc in resultats
        ]
    }