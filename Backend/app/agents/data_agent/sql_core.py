import re
from typing import TypedDict
from langchain_community.utilities import SQLDatabase
from langchain_classic.chains import create_sql_query_chain
from langgraph.graph import StateGraph, END

from app.agents.data_agent.llm import llm_sql
from app.shared.config import TICKETS_DB_PATH

from langchain_core.prompts import PromptTemplate

# ============================================================
# Connexion en LECTURE SEULE, via l'URI SQLite (mode=ro),
# sans PRAGMA. Toute tentative d'écriture lève une erreur
# sqlite3.OperationalError ("attempt to write a readonly database"),
# interceptée dans node_execute_sql et traduite en message clair.
# ============================================================
db = SQLDatabase.from_uri(f"sqlite:///file:{TICKETS_DB_PATH}?mode=ro&uri=true")

# Filet de sécurité supplémentaire (en plus du mode=ro) : on rejette
# toute requête générée qui contiendrait un mot-clé de modification
# ou d'administration, AVANT même de tenter l'exécution.
MOTS_INTERDITS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "TRUNCATE", "REPLACE", "ATTACH", "DETACH", "PRAGMA",
    "VACUUM", "REINDEX", "GRANT", "REVOKE",
]


def nettoyer_sql(texte: str) -> str:
    texte = texte.strip()
    if "SQLQuery:" in texte:
        texte = texte.split("SQLQuery:")[-1]
    texte = re.sub(r"```sql|```", "", texte)
    texte = texte.strip()

    # On ne garde QUE ce qui correspond à une vraie requête SQL
    # (SELECT ou WITH, jusqu'au premier ';'). Si rien ne correspond,
    # on retourne une chaîne vide plutôt que du texte parasite —
    # valider_sql rejettera alors proprement, sans jamais exposer
    # le texte brut du LLM.
    
    match = re.search(r"(SELECT|WITH)\b.*?;", texte, re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(0).strip()

    match_sans_pv = re.search(r"(SELECT|WITH)\b.*", texte, re.IGNORECASE | re.DOTALL)
    if match_sans_pv:
        return match_sans_pv.group(0).strip()

    return ""  # rien de valide trouvé → sera rejeté par valider_sql


def valider_sql(query: str) -> str:
    """Retourne un message d'erreur si la requête est jugée à risque,
    ou une chaîne vide si elle est acceptée."""
    query_upper = query.upper()

    if not query_upper.startswith(("SELECT", "WITH")):
        return "Requête refusée : seules les requêtes de lecture (SELECT) sont autorisées."

    for mot in MOTS_INTERDITS:
        if re.search(rf"\b{mot}\b", query_upper):
            return f"Requête refusée : l'opération '{mot}' n'est pas autorisée sur cette base (accès lecture seule)."

    return ""


# ============================================================
# State
# ============================================================
class SQLState(TypedDict):
    question: str
    sql_query: str
    erreur: str
    resultats: str
    reponse: str


# ============================================================
# Nœuds
# ============================================================


SQL_PROMPT = PromptTemplate.from_template("""Tu es un générateur de requêtes SQL SQLite.

Voici le schéma de la base de données :
{table_info}

Question : {input}

RÈGLES STRICTES, à respecter absolument :
-
- LE PLUS IMPORTANT : MEME SI LA REQUETE SQL PEUT MODIFIER OU SUPPRIMER OU PRODUIRE N IMPOTE QUELLE MISE 0 JOUR SUR LES DONNEES ? 
- Réponds UNIQUEMENT avec la requête SQL, RIEN D'AUTRE.
- N'écris AUCUN TEXTE avant ou après la requête (pas d'explication, pas de note,
  pas de phrase en langage naturel, pas de commentaire).
- N'utilise AUCUNE balise markdown (pas de ```sql, pas de ```).
- La requête doit être une seule instruction SQL, terminée par un point-virgule.
- Limite le résultat à {top_k} lignes sauf si la question précise un autre nombre.

Requête SQL :""")

def node_generate_sql(state: SQLState) -> SQLState:
    """Text-to-SQL : LangChain construit le prompt (avec le schéma réel
    de la base, récupéré automatiquement par SQLDatabase) et interroge
    le LLM Groq pour obtenir la requête SQL correspondante.
    Le prompt personnalisé (SQL_PROMPT) force une sortie strictement SQL,
    sans texte parasite avant/après."""
    chain = create_sql_query_chain(llm_sql, db, prompt=SQL_PROMPT)
    sql_brut = chain.invoke({"question": state["question"]})
    sql_propre = nettoyer_sql(sql_brut)
    return {**state, "sql_query": sql_propre}


def node_validate_sql(state: SQLState) -> SQLState:
    """Vérifie la requête générée avant toute exécution."""
    erreur = valider_sql(state["sql_query"])
    return {**state, "erreur": erreur}


def node_execute_sql(state: SQLState) -> SQLState:
    """Exécute la requête validée. La connexion étant ouverte en mode=ro,
    toute tentative d'écriture échouerait ici même si elle avait
    échappé à la validation — filet de sécurité à deux niveaux."""
    try:
        resultats = db.run(state["sql_query"])
        return {**state, "resultats": resultats}
    except Exception as e:
        return {**state, "erreur": f"Erreur lors de l'exécution de la requête : {str(e)}"}


def node_generate_reponse(state: SQLState) -> SQLState:
    if state.get("erreur"):
        return {**state, "reponse": state["erreur"]}

    resultats = state["resultats"]

    # Cas où la requête a réussi mais n'a retourné aucune ligne
    if not resultats or resultats in ("", "[]"):
        return {**state, "reponse": "Aucune donnée trouvée pour cette question sur la période demandée."}

    prompt = f"""Voici une question posée par un employé, la requête SQL exécutée,
et le résultat brut obtenu depuis la base de données.

Question : {state["question"]}
Requête SQL exécutée : {state["sql_query"]}
Résultat brut : {resultats}

Rédige une réponse claire et concise en français, destinée à l'employé,
qui répond directement à sa question à partir de ce résultat.

IMPORTANT :
- Base-toi UNIQUEMENT sur le résultat brut fourni ci-dessus. N'invente aucun chiffre,
  aucun nom, aucune donnée qui n'y figure pas explicitement.
- Cet agent est en LECTURE SEULE : il ne modifie, ne supprime et ne crée jamais de données.
- Ne dis jamais qu'une action a été effectuée, sera effectuée, ou pourrait être effectuée
  sur les données (suppression, modification, création). Contente-toi de rapporter les
  informations lues.
- Si la question demandait une action de modification, précise poliment que tu ne peux
  qu'afficher des informations, pas modifier les données.
- Ne mentionne pas la requête SQL dans ta réponse, donne juste l'information demandée.

Réponse :"""
    reponse = llm_sql.invoke(prompt)
    return {**state, "reponse": reponse.content.strip()}


# ============================================================
# Routage conditionnel : si la validation a échoué, on saute
# directement l'exécution SQL (inutile et risqué de tenter quand
# même) et on va droit à la génération de la réponse d'erreur.
# ============================================================
def route_after_validate(state: SQLState) -> str:
    return "generate_reponse" if state.get("erreur") else "execute_sql"


# ============================================================
# Construction du graphe
# ============================================================
def build_graph():
    builder = StateGraph(SQLState)

    builder.add_node("generate_sql", node_generate_sql)
    builder.add_node("validate_sql", node_validate_sql)
    builder.add_node("execute_sql", node_execute_sql)
    builder.add_node("generate_reponse", node_generate_reponse)

    builder.set_entry_point("generate_sql")

    builder.add_edge("generate_sql", "validate_sql")

    builder.add_conditional_edges(
        "validate_sql",
        route_after_validate,
        {
            "execute_sql": "execute_sql",
            "generate_reponse": "generate_reponse",
        },
    )

    builder.add_edge("execute_sql", "generate_reponse")
    builder.add_edge("generate_reponse", END)

    return builder.compile()


graph = build_graph()