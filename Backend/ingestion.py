import pdfplumber
import glob
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

load_dotenv()


def extract_sections(pdf_path):
    """Découpe un PDF en sections, en se basant sur le style réel du texte
    (taille de police + gras) pour détecter les titres, plutôt que de deviner
    à partir du texte brut."""
    sections = []
    current_title = None
    current_content = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for line in page.extract_text_lines():
                chars = line.get("chars", [])
                if not chars:
                    continue
                size = chars[0]["size"]
                font = chars[0]["fontname"]
                is_heading = "Bold" in font and size >= 13.0

                if is_heading:
                    # Nouvelle section détectée : on sauvegarde la précédente d'abord
                    if current_title is not None and current_content:
                        sections.append((current_title, "\n".join(current_content)))
                    current_title = line["text"]
                    current_content = []
                else:
                    current_content.append(line["text"])

        # Ne pas oublier la dernière section en cours à la fin du document
        if current_title is not None and current_content:
            sections.append((current_title, "\n".join(current_content)))

    return sections


def build_chunks_from_pdf(pdf_path):
    """Transforme les sections extraites en objets Document LangChain,
    prêts à être stockés dans Chroma."""
    sections = extract_sections(pdf_path)
    docs = []
    for title, content in sections:
        full_text = f"{title}\n{content}"
        docs.append(Document(
            page_content=full_text,
            metadata={"source": pdf_path}
        ))
    return docs


#testing oumaima branch 


# --- Construction de tous les chunks, document par document ---
final_chunks = []
pdf_paths = glob.glob("documents/*.pdf")
print(f"Nombre de documents trouvés : {len(pdf_paths)}")

for pdf_path in pdf_paths:
    chunks = build_chunks_from_pdf(pdf_path)
    final_chunks.extend(chunks)

print(f"Nombre de chunks créés : {len(final_chunks)}")

# Embedding Gemini utilisé UNIQUEMENT pour le stockage final dans Chroma
embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

vectorstore = Chroma.from_documents(
    documents=final_chunks,
    embedding=embeddings,
    persist_directory="chroma_db"
)

print("Chunks stockés dans ChromaDB avec succès")
