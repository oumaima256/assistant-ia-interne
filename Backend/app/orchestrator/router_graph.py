from app.shared.llm import llm
from app.agents.rag_agent.rag_core import graph as rag_graph
from app.agents.data_agent.sql_core import graph as sql_graph


def classifier_agent(question: str) -> str:
    prompt = f"""Tu dois orienter une question d'employé vers le bon système.

Deux systèmes disponibles :

- rag : pour les questions sur des procédures, des règles, des délais,
  des démarches à suivre, de la documentation interne (ex: "comment
  demander un congé ?", "quelle est la procédure VPN ?").

- sql : pour les questions chiffrées ou analytiques portant sur les
  tickets de support, les départements ou les employés (ex: "combien
  de tickets sont ouverts ?", "quel département a le plus de tickets ?",
  "temps de résolution moyen par catégorie ?").

Question : {question}

Réponds uniquement par :
rag
ou
sql
"""
    reponse = llm.invoke(prompt)
    choix = reponse.content.strip().lower()
    return "sql" if "sql" in choix else "rag"


def ask(question: str) -> dict:
    agent = classifier_agent(question)

    if agent == "sql":
        state = sql_graph.invoke({
            "question": question,
            "sql_query": "",
            "erreur": "",
            "resultats": "",
            "reponse": "",
        })
        chunks = []
        return {
            "agent_utilise": "sql",
            "reponse": state["reponse"],
            "type_question": None,
            "documents_selectionnes": [],
            "chunks": chunks,
            "nombre_chunks": len(chunks),
            "sql_query": state["sql_query"],
        }

    state = rag_graph.invoke({
        "question": question,
        "type_question": "",
        "docs_pertinents": [],
        "resultats": [],
        "contexte": "",
        "reponse": "",
    })
    chunks = [
        {
            "source": doc.metadata.get("source", "inconnue"),
            "extrait": doc.page_content[:300]
        }
        for doc in state["resultats"]
    ]
    return {
        "agent_utilise": "rag",
        "reponse": state["reponse"],
        "type_question": state["type_question"],
        "documents_selectionnes": state["docs_pertinents"],
        "chunks": chunks,
        "nombre_chunks": len(chunks),
        "sql_query": None,
    }