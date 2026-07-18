from dotenv import load_dotenv
from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

load_dotenv()

loader = DirectoryLoader("documents/", glob="*.pdf", loader_cls=PyPDFLoader)
documents = loader.load()
print(f"Nombre de documents chargés : {len(documents)}")
#chunking
splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=50)
chunks = splitter.split_documents(documents)
print(f"Nombre de chunks créés : {len(chunks)}")

embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    persist_directory="chroma_db"
)

print("Chunks stockés dans ChromaDB avec succès")