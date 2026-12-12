# Intertech Talents

Jeu de rencontres : les participants choisissent un pseudo, puis associent les anecdotes aux personnes rencontrées. Chaque réponse correcte rapporte un point. Le classement est partagé et actualisé toutes les 15 secondes.

## Lancer en local

Python 3.10+ est nécessaire :

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Ouvrir http://localhost:8000 sur l'écran de l'événement : il affiche le classement et le QR code. Les participants scannent ce QR code pour accéder à la page de jeu `/play` sur leur téléphone. La base SQLite est créée automatiquement avec 12 talents fictifs. Laisser le serveur en fonctionnement pendant le jeu.

## Publier en ligne

Déployer sur un hébergement Python disposant d'un **disque persistant**, avec une seule instance et un seul worker. Définir les variables d'environnement :

- `PUBLIC_URL` : URL HTTPS publique, par exemple `https://talents.example.com` (utilisée par le QR code).
- `DATABASE_PATH` : chemin de la base sur le disque persistant, par exemple `/data/talents.sqlite3`. Le dossier doit exister et être accessible en écriture.
- `PORT` : port fourni par l'hébergeur.

Commande de démarrage : `gunicorn --workers 1 --bind 0.0.0.0:$PORT app:app`.

Le serveur Flask intégré est destiné aux essais locaux. Ne pas utiliser plusieurs instances avec SQLite : leurs données et classements ne seraient pas partagés. Sans disque persistant, les données peuvent être perdues lors d'un redémarrage ou redéploiement. Sauvegarder la base avant l'événement. L'application n'est pas encore hébergée par ce projet : le QR code ne sera accessible sur Internet qu'après déploiement.

## Gérer l'événement depuis le terminal VS Code

Dans le terminal, depuis le dossier du projet et avec le même `DATABASE_PATH` que l'application si tu l'as personnalisé :

```sh
.venv/bin/flask --app app reset-players
```

Confirmer avec `y` pour supprimer tous les joueurs et leurs scores ; les talents restent en place. Les joueurs devront choisir un nouveau pseudo sur leur téléphone. Le classement se met à jour au plus tard après 15 secondes.

Pour importer un fichier CSV :

```sh
.venv/bin/flask --app app import-talents exemple-talents.csv
```

Remplacer `exemple-talents.csv` par le chemin du fichier. Il doit être encodé en UTF-8 avec les colonnes `prenom`, `nom`, `specialite` (séparées par une virgule ou un point-virgule). Voir [exemple-talents.csv](exemple-talents.csv). Les champs contenant des virgules doivent être entre guillemets.

**L'import remplace toute la liste et remet tous les scores à zéro.** Les pseudos restent dans le classement. L'import vérifie le fichier avant de remplacer les données.

## À savoir

- Les réponses ignorent les accents et la casse et tolèrent un nombre limité de fautes ; les noms très courts doivent être exacts. Prénom et nom doivent être saisis.
- Lors de la saisie, le jeu propose les noms de la liste importée, sans les associer aux anecdotes. Les noms sont donc visibles par les participants.
- Le pseudo et la progression sont associés à un jeton stocké dans le navigateur : changer d'appareil ou effacer les données du navigateur crée une nouvelle partie.
- Cette version est conçue pour un jeu convivial, pas pour un concours à enjeu : il n'y a pas de vérification d'identité ni de protection avancée contre la triche ou les tentatives automatisées.
- Le QR code utilise `PUBLIC_URL` si elle est définie, sinon l'adresse utilisée pour ouvrir la page. Pour un accès depuis d'autres appareils, ne pas utiliser `localhost`.
