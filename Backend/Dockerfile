FROM python:3.13-slim #telecharge image de base qui contient python 3.13 et linux minimaliste

WORKDIR /app  # crée dossier de travail dans cette image

COPY requirements.txt . # copie ce fichier dans le dossier de travail de l image
RUN pip install --no-cache-dir -r requirements.txt   #installe les dépendances du projet 

COPY . .   # copie tous les fichiers du projet dans le dossier de travail de l image

EXPOSE 8000 # le conteneur final construit à partir de cette image est prévu ecouter sur le port 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]