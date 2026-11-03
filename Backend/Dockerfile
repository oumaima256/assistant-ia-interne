# Télécharge l'image de base qui contient Python 3.13 et Linux minimaliste
FROM python:3.13-slim

# Crée le dossier de travail dans l'image
WORKDIR /app

# Copie le fichier des dépendances dans le dossier de travail de l'image
COPY requirements.txt .

# Installe les dépendances du projet
RUN pip install --no-cache-dir -r requirements.txt

# Copie tous les fichiers du projet dans le dossier de travail de l'image
COPY . .

# Le conteneur final construit à partir de cette image écoute sur le port 8000
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]