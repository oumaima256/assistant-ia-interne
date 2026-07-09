# Assistant IA interne — Chatbot LangGraph

Ce projet consiste à créer un chatbot interne pour l'entreprise, basé sur deux agents spécialisés : un agent support et un agent données. LangGraph est utilisé pour modéliser les échanges entre l'utilisateur et le chatbot sous forme d'un graphe (un État, des Nœuds, des transitions), avec un État spécial (MessagesState) qui garde l'historique de la conversation.

Un nœud routeur, qui s'appuie sur Gemini pour analyser la question posée, décide vers quel agent l'envoyer. Une transition conditionnelle exécute ensuite cette décision en dirigeant le flux vers un seul agent à la fois( représenté par un noeud). L'agent choisi traite la question et formule sa réponse, qui est renvoyée à l'utilisateur.

## Stack technique

Le projet repose sur langgraph pour la construction du graphe (State, Nœuds, Edges), et sur langchain pour les briques de base utilisées en interne par LangGraph (structuration des messages et des prompts). La connexion au modèle se fait via langchain-google-genai, le connecteur spécifique à l'API Gemini. La clé API est chargée depuis un fichier .env grâce à python-dotenv, pour ne jamais l'écrire en dur dans le code. Le projet utilise aussi un environnement virtuel Python (venv) pour isoler ses dépendances du reste des projets sur la machine.

## Structure du projet

Le dossier contient un environnement virtuel (venv, non versionné), un fichier .env pour la clé API (non versionné), un .gitignore, deux scripts Python (test_llm.py pour le test initial, premier_graphe.py pour le premier graphe LangGraph fonctionnel), et ce README.

## Installation

Cloner le dépôt, créer et activer un environnement virtuel, puis installer les dépendances :

    git clone https://github.com/oumaima256/assistant-ia-interne.git
    cd assistant-ia-interne
    python -m venv venv
    venv\Scripts\activate
    pip install langgraph langchain langchain-google-genai python-dotenv

Créer ensuite un fichier .env à la racine du projet contenant :

    GOOGLE_API_KEY=API_KEY

Tester l'installation, puis lancer le premier graphe :

    python test_llm.py : pour essayer de faire une interaction avec le llm.
    python premier_graphe.py: representation d'un graphe simple à un seul noeud qui represente un seul model , un state qui permet de garder l'historique de la discussion grace à MessagesState.

## État d'avancement

L'environnement de développement est en place (venv, Python 3.13.9, dépendances installées), et la clé API Gemini est configurée via Google AI Studio (palier gratuit). La clé est sécurisée dans .env, exclu du suivi Git avec venv/ grâce au .gitignore.

Le premier appel simple à Gemini a été validé (test_llm.py), confirmant que toute la chaîne fonctionne (environnement, clé, réseau, réponse). Le premier graphe LangGraph est également fonctionnel (premier_graphe.py) : un seul nœud pour l'instant, avec un flux START → agent → END. Le projet est versionné sur Git et poussé sur GitHub.

Reste à construire : l'agent support avec RAG sur les documents internes (semaines 2-3), l'agent données avec génération de requêtes pandas/SQL (semaine 4), le nœud routeur et la transition conditionnelle pour connecter les deux agents (semaine 5), l'interface utilisateur avec Streamlit (semaine 6), et les garde-fous — validation, logs, gestion d'erreurs (semaine 7).

## Prochaine étape

Semaine 2 : construction de l'agent support — ingestion des documents internes, mise en place d'une base vectorielle avec ChromaDB, première chaîne RAG.