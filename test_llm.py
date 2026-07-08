from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

# Charge les variables du fichier .env (dont ta clé API)
load_dotenv()

# Initialise le modèle
llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash")

# Envoie un message simple et affiche la réponse
response = llm.invoke("Dis-moi bonjour en une phrase.")
print(response.content)