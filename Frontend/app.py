import streamlit as st
import requests

BACKEND_URL = "http://localhost:8000"  # nom du service dans docker-compose

st.set_page_config(page_title="Assistant IA interne", page_icon="💬")
st.title("💬 Assistant IA interne — Support")

question = st.text_input("Pose ta question :")

if st.button("Envoyer") and question.strip():
    with st.spinner("Recherche en cours..."):
        response = requests.post(f"{BACKEND_URL}/ask", json={"question": question})
        data = response.json()

    st.subheader("Réponse")
    st.write(data["reponse"])

    with st.expander("Détails techniques (debug)"):
        st.write(f"**Type de question détecté :** {data['type_question']}")
        if data["documents_selectionnes"]:
            st.write(f"**Documents sélectionnés :** {data['documents_selectionnes']}")
        st.write(f"**Nombre de chunks récupérés :** {data['nombre_chunks']}")
        for i, chunk in enumerate(data["chunks"], start=1):
            st.markdown(f"**Chunk {i}** — `{chunk['source']}`")
            st.text(chunk["extrait"])