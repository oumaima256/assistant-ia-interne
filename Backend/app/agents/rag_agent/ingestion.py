import pdfplumber
import glob
import json
import hashlib
from langchain_core.documents import Document
from langchain_chroma import Chroma

from app.shared.llm import embeddings
from app.shared.config import CATALOGUE_PATH, CHROMA_DB_PATH, DOCUMENTS_PATH


def hash_fichier(pdf_path: str) -> str:
    """Empreinte unique du contenu du fichier. Si le PDF change (même nom),
    le hash change aussi, ce qui force la régénération du résumé."""
    with open(pdf_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def charger_catalogue_existant() -> dict:
    """Charge le catalogue déjà généré lors d'un précédent lancement,
    ou un dict vide si c'est le premier lancement."""
    try:
        with open(CATALOGUE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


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
                    if current_title is not None and current_content:
                        sections.append((current_title, "\n".join(current_content)))
                    current_title = line["text"]
                    current_content = []
                else:
                    current_content.append(line["text"])

        if current_title is not None and current_content:
            sections.append((current_title, "\n".join(current_content)))

    return sections


def resumer_document(llm, texte_complet: str, nom_fichier: str) -> str:
    """Génère un résumé orienté routage : liste concrète des thématiques
    couvertes, pour que le classifier puisse distinguer précisément
    ce document des autres.
    (Non utilisée pour l'instant : les résumés viennent du catalogue restauré.)"""
    prompt = f"""Voici le contenu complet du document "{nom_fichier}" :

{texte_complet}

Rédige un résumé structuré de ce document, destiné à un système de routage automatique
qui doit décider si une question peut être répondue par ce document.

Le résumé doit lister explicitement et de façon concrète :
- l'objectif du document
- chaque procédure, délai, condition ou cas particulier qu'il couvre
- les mots-clés métier importants qu'il contient

Sois exhaustif, y compris sur les sujets secondaires ou les cas exceptionnels.
Ne fais PAS de résumé vague ou général de type "ce document explique X" —
énumère concrètement les éléments qu'il contient, comme dans cet exemple de style :

"Procédure X : objectif du document, délai A pour le cas 1, délai B pour le cas 2,
étapes de la démarche (action 1, action 2, action 3), cas particulier de Y et
justificatif à fournir, contact du support en cas de problème."

Résumé :"""
    reponse = llm.invoke(prompt)
    return reponse.content.strip()


def normaliser_chemin(p):
    """Clé stable 'documents\\<nom>.pdf' (format d'origine du catalogue),
    quel que soit l'OS et que le chemin soit absolu ou relatif."""
    nom = str(p).replace("\\", "/").split("/")[-1]
    return "documents\\" + nom

def construire_catalogue_et_chunks(pdf_paths):
    """Génère uniquement les chunks. Les résumés viennent du catalogue
    existant (restauré depuis GitHub) : aucun appel LLM."""
    catalogue_brut = charger_catalogue_existant()
    catalogue_existant = {normaliser_chemin(k): v for k, v in catalogue_brut.items()}
    nouveau_catalogue = {}
    final_chunks = []

    for pdf_path in pdf_paths:
        sections = extract_sections(pdf_path)

        if not sections:
            print(f"⚠️  Aucune section détectée dans {pdf_path} — document ignoré.")
            continue

        cle = normaliser_chemin(pdf_path)
        entree = catalogue_existant.get(cle)

        if entree:
            nouveau_catalogue[cle] = entree
        else:
            print(f"⚠️  {pdf_path} absent du catalogue — chunks créés, mais pas de résumé.")

        for titre, contenu in sections:
            final_chunks.append(Document(
                page_content=f"{titre}\n{contenu}",
                metadata={"source": cle}
            ))

    return nouveau_catalogue, final_chunks


if __name__ == "__main__":
    pdf_paths = glob.glob(f"{DOCUMENTS_PATH}/*.pdf")
    print(f"Nombre de documents trouvés : {len(pdf_paths)}")

    catalogue, final_chunks = construire_catalogue_et_chunks(pdf_paths)

    print(f"Nombre de chunks créés : {len(final_chunks)}")

    vectorstore = Chroma.from_documents(
        documents=final_chunks,
        embedding=embeddings,
        persist_directory=CHROMA_DB_PATH
    )
    print("Chunks stockés dans ChromaDB avec succès")

    if catalogue:
        with open(CATALOGUE_PATH, "w", encoding="utf-8") as f:
            json.dump(catalogue, f, ensure_ascii=False, indent=2)
        print(f"Catalogue de résumés sauvegardé dans {CATALOGUE_PATH} ({len(catalogue)} documents)")
    else:
        print("⚠️  Catalogue vide : fichier existant conservé, non écrasé.")