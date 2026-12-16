import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_groq import ChatGroq
from app.shared import config  # déclenche load_dotenv()

# Embeddings : on garde Gemini, sinon la base Chroma existante serait incompatible
embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

# LLM de chat : Groq, nom configurable dans le .env (variable GROQ_MODEL)
llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
)