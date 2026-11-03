import os
from dotenv import load_dotenv

load_dotenv()

# --- Agent RAG ---
RAG_AGENT_DIR = os.path.join(os.path.dirname(__file__), "..", "agents", "rag_agent")

CATALOGUE_PATH = os.path.join(RAG_AGENT_DIR, "catalogue_resumes.json")
CHROMA_DB_PATH = os.path.join(RAG_AGENT_DIR, "chroma_db")
DOCUMENTS_PATH = os.path.join(RAG_AGENT_DIR, "documents")

# --- Agent données ---
DATA_AGENT_DIR = os.path.join(os.path.dirname(__file__), "..", "agents", "data_agent")
TICKETS_DB_PATH = os.path.join(DATA_AGENT_DIR, "db", "tickets.db")