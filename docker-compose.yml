version: "3.9"

services:
  backend:
    build: ./Backend
    container_name: rag_backend
    ports:
      - "8000:8000"
    env_file:
      - .env
    volumes:
      - ./Backend/chroma_db:/app/chroma_db
      - ./Backend/documents:/app/documents

  frontend:
    build: ./Front
    container_name: rag_frontend
    ports:
      - "8501:8501"
    depends_on:
      - backend