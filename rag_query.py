from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI

load_dotenv()

embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash")

vectorstore = Chroma(
    persist_directory="chroma_db",
    embedding_function=embeddings
)

while True:
    question = input("Pose ta question (ou tape 'quit' pour arrêter) : ")

    if question == "quit":
        break

    resultats = vectorstore.similarity_search(question, k=4)

    contexte = "\n\n".join([doc.page_content for doc in resultats])
    print(f"Contexte trouvé : {contexte}")

    prompt = f"""Tu es un assistant qui répond aux questions des employés en te basant uniquement sur le contexte fourni ci-dessous, extrait de la documentation interne de l'entreprise.

    Consignes :
    - Réponds de façon complète : si plusieurs étapes, conditions ou cas particuliers pertinents à la question figurent dans le contexte, inclus-les tous, même les cas exceptionnels ou secondaires.
    - Ne filtre pas une information sous prétexte qu'elle te semble moins "technique" ou moins centrale — si elle répond à la question posée, elle doit apparaître.
    - Reste fidèle au contexte : ne reformule pas au point de changer le sens, et n'ajoute aucune information qui n'y figure pas.
    - Si la réponse ne se trouve pas du tout dans ce contexte, dis clairement que tu ne sais pas, plutôt que d'inventer une réponse
    - discerne toutes les informations pertinentes qui repondent à la question.

    Contexte :
    {contexte}

    Question : {question}

    Réponse :"""

    reponse = llm.invoke(prompt)
    print(reponse.content)