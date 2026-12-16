from langchain_chroma import Chroma
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
import json

from app.shared.llm import embeddings, llm
from app.shared.config import CATALOGUE_PATH, CHROMA_DB_PATH

vectorstore = Chroma(
    persist_directory=CHROMA_DB_PATH,
    embedding_function=embeddings
)

try:
    with open(CATALOGUE_PATH, "r", encoding="utf-8") as f:
        _catalogue_brut = json.load(f)
    CATALOGUE_RESUMES = {doc: infos["resume"] for doc, infos in _catalogue_brut.items()}
except FileNotFoundError:
    raise RuntimeError(
        f"{CATALOGUE_PATH} introuvable — lance ingestion.py avant de démarrer le backend."
    )


def classifier_question(llm, question: str, catalogue: dict) -> str:
    resume_catalogue = "\n".join(
        [f"- {doc} : {resume}" for doc, resume in catalogue.items()]
    )

    prompt = f"""
Voici les documents disponibles avec leur résumé :

{resume_catalogue}

Tu dois classer la question en une seule catégorie :

- cible :
La réponse peut être obtenue à partir d'UN SEUL document de la liste ci-dessus,
même si plusieurs informations provenant de ce document sont nécessaires.

- agregation :
La réponse nécessite des informations provenant de PLUSIEURS documents
différents de la liste ci-dessus.

IMPORTANT :
- Le critère est uniquement le nombre de documents nécessaires.
- Ne considère PAS le nombre d'informations demandées.
- Une question demandant tous les délais, toutes les étapes ou un résumé complet
d'un seul document reste une question "cible".
- Une question est "agregation" uniquement si les éléments de réponse doivent être
recherchés dans plusieurs fichiers différents.

Exemples :

Question :
Quels sont les délais concernant les congés ?
Réponse :
cible

Question :
Explique toute la procédure VPN.
Réponse :
cible

Question :
Comment demander un matériel et configurer un VPN ?
Réponse :
agregation

Question :
Comment réinitialiser mon mot de passe et demander des congés ?
Réponse :
agregation

Question à classer (c'est la vraie question de l'employé, elle n'est jamais vide) :
{question}

Réponds par un seul mot, sans phrase ni ponctuation : cible ou agregation.
"""

    reponse = llm.invoke(prompt)
    texte = reponse.content.strip().lower().replace("é", "e")
    if texte.startswith("agr"):
        return "agregation"
    if texte.startswith("cible"):
        return "cible"
    print(f"⚠️ Classification inattendue : {texte!r} — traitée comme 'agregation'")
    return "agregation"


def selectionner_documents_pertinents(llm, question: str, catalogue: dict) -> list[str]:
    resume_catalogue = "\n".join([f"- {doc} : {resume}" for doc, resume in catalogue.items()])
    prompt = f"""Voici les documents disponibles avec leur résumé :
{resume_catalogue}

Question : {question}

Quels documents contiennent les éléments nécessaires pour répondre à cette question ?

IMPORTANT : recopie les noms de fichiers EXACTEMENT comme ils apparaissent ci-dessus, 
caractère pour caractère, y compris le préfixe "documents\\" et les antislashs.
Ne reformule pas, ne simplifie pas, ne retire aucune partie du chemin.

Exemple de format de réponse attendu :
documents\\procedure_demande_conges.pdf, documents\\procedure_acces_vpn.pdf

Réponds uniquement avec la liste des noms de fichiers exacts, séparés par une virgule, sans autre texte."""
    reponse = llm.invoke(prompt)
    noms = [n.strip() for n in reponse.content.split(",")]

    # Tolérant : on retrouve le document à partir du nom du fichier seul,
    # et on renvoie la clé exacte du catalogue (celle de la 'source' dans Chroma).
    par_nom = {doc.replace("\\", "/").split("/")[-1]: doc for doc in catalogue}
    resultat = []
    for n in noms:
        nom_fichier = n.replace("\\", "/").split("/")[-1].strip().strip("'\"` ")
        cle = par_nom.get(nom_fichier)
        if cle and cle not in resultat:
            resultat.append(cle)

    if not resultat:
        print(f"⚠️ Aucun document reconnu dans la réponse : {reponse.content!r}")
    return resultat


def rag_retrieval(llm, vectorstore, question: str, catalogue: dict):
    type_question = classifier_question(llm, question, catalogue)

    if type_question == "agregation":
        docs_pertinents = selectionner_documents_pertinents(llm, question, catalogue)

        if not docs_pertinents:
            return [], type_question, []

        retriever = vectorstore.as_retriever(
            search_kwargs={"k": 16, "filter": {"source": {"$in": docs_pertinents}}}
        )
        return retriever.invoke(question), type_question, docs_pertinents

    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
    return retriever.invoke(question), type_question, []


def generer_reponse(llm, contexte: str, question: str) -> str:
    prompt = f"""Tu es un assistant qui répond aux questions des employés en te basant uniquement sur le contexte fourni ci-dessous, extrait de la documentation interne de l'entreprise.

Consignes :
- Réponds de façon complète : si plusieurs étapes, conditions ou cas particuliers pertinents à la question figurent dans le contexte, inclus-les tous, même les cas exceptionnels ou secondaires.
- Ne filtre pas une information sous prétexte qu'elle te semble moins "technique" ou moins centrale — si elle répond à la question posée, elle doit apparaître.
- Reste fidèle au contexte : ne reformule pas au point de changer le sens, et n'ajoute aucune information qui n'y figure pas.
- Si la réponse ne se trouve pas du tout dans ce contexte, dis clairement que tu ne sais pas, plutôt que d'inventer une réponse.
- Attention, n'invente pas une réponse si les informations nécessaires pour répondre n'existent pas.
- Discerne toutes les informations pertinentes qui répondent à la question.

Contexte :
{contexte}

Question : {question}

Réponse :"""

    reponse = llm.invoke(prompt)
    return reponse.content


def repondre(llm, vectorstore, question: str, catalogue: dict):
    resultats, type_question, docs_pertinents = rag_retrieval(llm, vectorstore, question, catalogue)
    contexte = "\n\n".join([doc.page_content for doc in resultats])
    reponse = generer_reponse(llm, contexte, question)
    return reponse, resultats, type_question, docs_pertinents

# ============================================================
# Partie LangGraph
# ============================================================

class RAGState(TypedDict):
    question: str
    type_question: str
    docs_pertinents: List[str]
    resultats: list
    contexte: str
    reponse: str


def node_classify(state: RAGState) -> RAGState:
    """Nœud 1 : détermine si la question est 'cible' ou 'agregation'."""
    type_q = classifier_question(llm, state["question"], CATALOGUE_RESUMES)
    return {**state, "type_question": type_q}


def node_select_documents(state: RAGState) -> RAGState:
    """Nœud 2 (uniquement branche agregation) : sélectionne les documents
    concernés par la question, avant la recherche vectorielle."""
    docs = selectionner_documents_pertinents(llm, state["question"], CATALOGUE_RESUMES)
    return {**state, "docs_pertinents": docs}


def node_retrieve(state: RAGState) -> RAGState:
    """Nœud 3 : recherche vectorielle. Se base sur docs_pertinents (résultat
    réel de la sélection), pas sur type_question (simple intention), pour
    rester robuste même si la sélection de documents échoue silencieusement."""
    question = state["question"]
    docs_pertinents = state.get("docs_pertinents")

    if docs_pertinents:
        retriever = vectorstore.as_retriever(
            search_kwargs={"k": 16, "filter": {"source": {"$in": docs_pertinents}}}
        )
    else:
        retriever = vectorstore.as_retriever(search_kwargs={"k": 4})

    resultats = retriever.invoke(question)
    return {**state, "resultats": resultats}


def node_generate(state: RAGState) -> RAGState:
    """Nœud 4 : génère la réponse finale à partir des chunks récupérés."""
    contexte = "\n\n".join([doc.page_content for doc in state["resultats"]])
    reponse = generer_reponse(llm, contexte, state["question"])
    return {**state, "contexte": contexte, "reponse": reponse}


def route_after_classify(state: RAGState) -> str:
    """Décide vers quel nœud aller après classify, selon le type détecté."""
    return "select_documents" if state["type_question"] == "agregation" else "retrieve"


def build_graph():
    """Construit et compile le graphe LangGraph."""
    builder = StateGraph(RAGState)

    builder.add_node("classify", node_classify)
    builder.add_node("select_documents", node_select_documents)
    builder.add_node("retrieve", node_retrieve)
    builder.add_node("generate", node_generate)

    builder.set_entry_point("classify")

    builder.add_conditional_edges(
        "classify",
        route_after_classify,
        {
            "select_documents": "select_documents",
            "retrieve": "retrieve",
        },
    )

    builder.add_edge("select_documents", "retrieve")
    builder.add_edge("retrieve", "generate")
    builder.add_edge("generate", END)

    return builder.compile()


graph = build_graph()