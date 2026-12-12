# Intertech Talents

Jeu de rencontres : les participants choisissent un pseudo, puis associent les anecdotes aux personnes rencontrées. Chaque réponse correcte rapporte un point. Le classement est partagé et actualisé toutes les 15 secondes.

## Lancer l'événement depuis son Mac avec Cloudflare

L'application et sa base de données restent sur le Mac. Cloudflare fournit une adresse publique pour que les participants jouent sur leur téléphone, même sur un autre réseau.

### 1. Préparer l'application (une seule fois)

Installer Python 3.10+ et [`cloudflared`](https://developers.cloudflare.com/tunnel/downloads/). Ouvrir le dossier du projet dans VS Code, puis ouvrir le terminal intégré (**Terminal > Nouveau terminal**) et exécuter :

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 2. Importer les talents

Modifier et enregistrer [exemple-talents.csv](exemple-talents.csv), puis exécuter dans le terminal :

```sh
.venv/bin/flask --app app import-talents talents.csv
```

Reset les players :

```sh
.venv/bin/flask --app app reset-players
```

Confirmer avec `y`. **L'import remplace tous les talents et remet les scores à zéro.** Les pseudos restent dans le classement. Modifier le CSV seul ne modifie pas la base : il faut relancer cette commande après chaque changement du fichier. Voir les détails du format dans [Importer les talents](#importer-les-talents).

### 3. Démarrer le tunnel Cloudflare

Dans le terminal VS Code :

```sh
cloudflared tunnel --url http://localhost:8000
```

Attendre l'adresse affichée qui ressemble à `https://quelque-chose.trycloudflare.com` et la copier. Ne pas copier une adresse de documentation Cloudflare. **Laisser ce terminal ouvert.**

### 4. Démarrer l'application

Ouvrir un **deuxième terminal** dans VS Code, toujours dans le dossier du projet, et lancer :

```sh
PUBLIC_URL="https://strategy-tries-warrant-toddler.trycloudflare.com" .venv/bin/python app.py
```

Remplacer l'adresse d'exemple par celle affichée à l'étape 3, sans ajouter `/play` à la fin. Laisser ce deuxième terminal ouvert.

### 5. Afficher le classement et tester

Ouvrir **http://localhost:8000** sur le Mac pour afficher le classement et le QR code. Scanner le QR code avec un téléphone : il doit ouvrir la page de jeu à l'adresse publique. Tester de préférence avec le Wi-Fi du téléphone désactivé pour vérifier l'accès depuis un autre réseau.

Garder le Mac allumé, connecté à Internet et les deux terminaux ouverts pendant l'événement. Pour arrêter, utiliser **Ctrl+C** dans chaque terminal. Après un redémarrage du Mac, recommencer aux étapes 3 et 4 ; inutile de réinstaller ou de réimporter le CSV si rien n'a changé.

L'adresse temporaire change à chaque démarrage du tunnel : il faut utiliser la nouvelle adresse dans `PUBLIC_URL`, redémarrer l'application et actualiser la page du classement pour obtenir le nouveau QR code. Toute personne disposant de cette adresse peut accéder à l'application. Les données transitent par Cloudflare.

**Attention :** les [Quick Tunnels Cloudflare](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) sont destinés aux tests et ne garantissent pas la disponibilité. Prévoir une solution de secours pour l'événement.

La base SQLite est créée automatiquement avec 12 talents fictifs lors du premier lancement ou import. Elle reste sur le Mac, même après un redémarrage.

## Alternative : héberger l'application en ligne

Déployer sur un hébergement Python disposant d'un **disque persistant**, avec une seule instance et un seul worker. Définir les variables d'environnement :

- `PUBLIC_URL` : URL HTTPS publique, par exemple `https://talents.example.com` (utilisée par le QR code).
- `DATABASE_PATH` : chemin de la base sur le disque persistant, par exemple `/data/talents.sqlite3`. Le dossier doit exister et être accessible en écriture.
- `PORT` : port fourni par l'hébergeur.

Commande de démarrage : `gunicorn --workers 1 --bind 0.0.0.0:$PORT app:app`.

Le serveur Flask intégré est destiné aux essais locaux. Ne pas utiliser plusieurs instances avec SQLite : leurs données et classements ne seraient pas partagés. Sans disque persistant, les données peuvent être perdues lors d'un redémarrage ou redéploiement. Sauvegarder la base avant l'événement.

## Gérer l'événement depuis le terminal VS Code

Dans le terminal, depuis le dossier du projet et avec le même `DATABASE_PATH` que l'application si tu l'as personnalisé :

```sh
.venv/bin/flask --app app reset-players
```

Confirmer avec `y` pour supprimer tous les joueurs et leurs scores ; les talents restent en place. Les joueurs devront choisir un nouveau pseudo sur leur téléphone. Le classement se met à jour au plus tard après 15 secondes.

### Importer les talents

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
