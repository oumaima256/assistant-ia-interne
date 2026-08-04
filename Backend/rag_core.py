from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_chroma import Chroma

load_dotenv()

embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash")

vectorstore = Chroma(
    persist_directory="chroma_db",
    embedding_function=embeddings
)

CATALOGUE_RESUMES = {
    r"documents\procedure_demande_conges.pdf": (
        "Procédure de demande de congés : objectif du document, délai à respecter pour une demande "
        "de plus de 3 jours consécutifs, délai pour une demande de moins de 3 jours, étapes de la "
        "demande (connexion à l'outil RH, sélection du type de congé, transmission au manager), "
        "délai dont dispose le manager pour répondre, procédure d'escalade aux ressources humaines "
        "en cas d'absence de réponse, cas particulier des congés exceptionnels (mariage, naissance, "
        "décès) et justificatif à fournir."
    ),
    r"documents\procedure_acces_vpn.pdf": (
        "Procédure d'accès VPN : objectif du document, prérequis (compte Active Directory, "
        "approbation du responsable hiérarchique), étapes de configuration (envoi de la demande via "
        "le portail IT, délai de création et d'envoi du certificat VPN, installation du client "
        "FortiClient, importation du certificat, connexion avec les identifiants Active Directory), "
        "cas des nouveaux collègues et délai d'accès, problèmes fréquents (erreur de certificat "
        "invalide, synchronisation de l'horloge système) et contact du support IT."
    ),
    r"documents\procedure_demande_materiel.pdf": (
        "Demande de matériel informatique : objectif du document, matériel standard fourni "
        "automatiquement à l'arrivée (ordinateur portable, chargeur, souris) et différence de "
        "configuration selon le poste, procédure de demande de matériel supplémentaire (ouverture "
        "de ticket, justification métier, validation du manager et du responsable IT), délai de "
        "traitement moyen pour du matériel standard, délai pour du matériel spécifique à commander, "
        "procédure de remplacement de matériel défectueux et délai de diagnostic par un technicien IT."
    ),
    r"documents\procedure_reinitialisation_mot_de_passe.pdf": (
        "Réinitialisation du mot de passe : objectif du document, cas du mot de passe expiré "
        "(délai d'expiration automatique tous les 90 jours, avertissement avant expiration, "
        "critères de complexité du nouveau mot de passe), cas du mot de passe oublié (portail de "
        "self-service, méthodes d'authentification par question de sécurité ou code SMS, procédure "
        "en cas d'impossibilité d'accès au portail avec contact du support IT), et bonnes pratiques "
        "de sécurité (non-réutilisation, non-communication par email)."
    ),
}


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

Question :
{question}

Réponds uniquement par :
cible
ou
agregation
"""

    reponse = llm.invoke(prompt)
    return reponse.content.strip().lower()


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
    return [n for n in noms if n in catalogue]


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