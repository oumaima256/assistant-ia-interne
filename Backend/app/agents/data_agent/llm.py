import os
from langchain_groq import ChatGroq
from app.shared import config  # déclenche load_dotenv()

llm_sql = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
)