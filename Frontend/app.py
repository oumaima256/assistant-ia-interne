import os
import streamlit as st
import requests

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Assistant IA interne Dynamix Services", page_icon="💬")
st.title("💬 Assistant IA interne — Support")

question = st.text_input("Pose ta question :")

if st.button("Envoyer") and question.strip():
    with st.spinner("Recherche en cours..."):
        response = requests.post(f"{BACKEND_URL}/ask", json={"question": question})
        if response.status_code != 200:
            st.error(f"Erreur du backend ({response.status_code}) : {response.text}")
            st.stop()

        data = response.json()

    st.subheader("Réponse")
    st.write(data["reponse"])

    agent = data.get("agent_utilise")
    if agent == "sql":
        st.caption("🗄️ Répondu par l'agent données (SQL)")
    elif agent == "rag":
        st.caption("📄 Répondu par l'agent documentation (RAG)")

    with st.expander("Détails techniques (debug)"):
        st.write(f"**Agent utilisé :** {agent}")

        if agent == "rag":
            st.write(f"**Type de question détecté :** {data['type_question']}")
            if data["documents_selectionnes"]:
                st.write(f"**Documents sélectionnés :** {data['documents_selectionnes']}")
            st.write(f"**Nombre de chunks récupérés :** {data['nombre_chunks']}")
            for i, chunk in enumerate(data["chunks"], start=1):
                st.markdown(f"**Chunk {i}** — `{chunk['source']}`")
                st.text(chunk["extrait"])

        elif agent == "sql":
            st.write("**Requête SQL générée :**")
            st.code(data["sql_query"], language="sql")