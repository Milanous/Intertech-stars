import csv
import io
import os
import secrets
import sqlite3
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import qrcode
import qrcode.image.svg
import click
from flask import Flask, abort, g, jsonify, redirect, request, send_from_directory


ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
app.config["DATABASE"] = os.environ.get("DATABASE_PATH", str(ROOT / "talents.sqlite3"))

DEMO_TALENTS = [
    ("Léa", "Martin", "A créé son premier jeu vidéo à 12 ans."),
    ("Hugo", "Bernard", "A contribué à un projet open source utilisé dans le monde entier."),
    ("Inès", "Petit", "Sait entraîner une intelligence artificielle à reconnaître des oiseaux."),
    ("Lucas", "Moreau", "A construit un robot capable de résoudre un Rubik's Cube."),
    ("Chloé", "Laurent", "A déjà participé à un hackathon de 48 heures en équipe."),
    ("Nathan", "Simon", "A développé une application pour aider à réduire le gaspillage alimentaire."),
    ("Sarah", "Michel", "Peut expliquer la cybersécurité avec un simple jeu de cartes."),
    ("Adam", "Lefebvre", "A programmé une installation lumineuse interactive."),
    ("Camille", "Roux", "A conçu un site web accessible aux personnes malvoyantes."),
    ("Yanis", "Dubois", "A créé un bot qui compose de la musique."),
    ("Emma", "Fournier", "A fabriqué une station météo connectée avec un Raspberry Pi."),
    ("Noah", "Girard", "A remporté un concours de programmation en équipe."),
]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    with app.app_context():
        connection = db()
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS talents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                specialty TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY,
                nickname TEXT NOT NULL,
                token TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS discoveries (
                player_id INTEGER NOT NULL REFERENCES players(id),
                talent_id INTEGER NOT NULL REFERENCES talents(id),
                discovered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (player_id, talent_id)
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        if not connection.execute("SELECT 1 FROM settings WHERE key = 'initialized'").fetchone():
            connection.executemany(
                "INSERT INTO talents (first_name, last_name, specialty) VALUES (?, ?, ?)",
                DEMO_TALENTS,
            )
            connection.execute("INSERT INTO settings (key, value) VALUES ('initialized', '1')")
        connection.commit()


def normalized(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return "".join(char for char in value if char.isalnum())


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def matches_name(guess, first, last):
    words = guess.strip().split()
    if len(words) < 2:
        return False
    expected = normalized(first + last)
    reverse = normalized(last + first)
    actual = normalized(guess)
    # Short names need an exact match; longer names tolerate at most two typos.
    allowance = 0 if len(expected) < 6 else min(2, len(expected) // 6)
    return min(edit_distance(actual, expected), edit_distance(actual, reverse)) <= allowance


def player():
    token = request.headers.get("X-Player-Token", "")
    if not token:
        abort(401, description="Choisis d'abord ton pseudo.")
    row = db().execute("SELECT id, nickname FROM players WHERE token = ?", (token,)).fetchone()
    if row is None:
        abort(401, description="Session introuvable. Choisis à nouveau ton pseudo.")
    return row


def text_field(data, key, maximum):
    value = data.get(key, "")
    if not isinstance(value, str):
        abort(400, description="Un champ contient une valeur invalide.")
    value = value.strip()
    if not value or len(value) > maximum:
        abort(400, description="Vérifie les champs renseignés.")
    return value


@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def handle_error(error):
    return jsonify(error=error.description), error.code


@app.get("/")
def index():
    if "play" in request.args:
        return redirect("/play")
    return send_from_directory(ROOT / "static", "display.html")


@app.get("/play")
def play():
    return send_from_directory(ROOT / "static", "index.html")


@app.get("/api/talents")
def talents():
    token = request.headers.get("X-Player-Token", "")
    if token:
        player()
    rows = db().execute("""
        SELECT t.id, t.specialty, d.player_id IS NOT NULL AS found
        FROM talents t
        LEFT JOIN players p ON p.token = ?
        LEFT JOIN discoveries d ON d.talent_id = t.id AND d.player_id = p.id
        ORDER BY t.id
    """, (token,)).fetchall()
    return jsonify([dict(row) for row in rows])


@app.get("/api/names")
def names():
    rows = db().execute("SELECT first_name, last_name FROM talents").fetchall()
    names = {f"{row['first_name']} {row['last_name']}" for row in rows}
    return jsonify(sorted(names, key=lambda name: (normalized(name), name)))


@app.post("/api/players")
def create_player():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        abort(400, description="Données invalides.")
    nickname = text_field(data, "nickname", 30)
    if len(nickname) < 2:
        abort(400, description="Le pseudo doit contenir au moins 2 caractères.")
    token = secrets.token_urlsafe(32)
    connection = db()
    connection.execute("INSERT INTO players (nickname, token) VALUES (?, ?)", (nickname, token))
    connection.commit()
    return jsonify(token=token, nickname=nickname), 201


@app.get("/api/me")
def me():
    return jsonify(nickname=player()["nickname"])


@app.post("/api/talents/<int:talent_id>/guess")
def guess(talent_id):
    current_player = player()
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        abort(400, description="Données invalides.")
    name = text_field(data, "name", 120)
    talent = db().execute("SELECT * FROM talents WHERE id = ?", (talent_id,)).fetchone()
    if talent is None:
        abort(404, description="Talent introuvable.")
    if not matches_name(name, talent["first_name"], talent["last_name"]):
        return jsonify(correct=False)
    connection = db()
    result = connection.execute(
        "INSERT OR IGNORE INTO discoveries (player_id, talent_id) VALUES (?, ?)",
        (current_player["id"], talent_id),
    )
    connection.commit()
    return jsonify(correct=True, already_found=result.rowcount == 0)


@app.get("/api/leaderboard")
def leaderboard():
    rows = db().execute("""
        SELECT p.nickname, COUNT(d.talent_id) AS score
        FROM players p LEFT JOIN discoveries d ON d.player_id = p.id
        GROUP BY p.id
        ORDER BY score DESC, p.created_at ASC, p.id ASC LIMIT 20
    """).fetchall()
    return jsonify([dict(row) for row in rows])


@app.get("/api/qr")
def qr():
    base = os.environ.get("PUBLIC_URL", "").strip().rstrip("/") or request.url_root.rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        abort(400, description="L'adresse publique de l'application est invalide.")
    image = qrcode.make(base + "/play", image_factory=qrcode.image.svg.SvgPathImage)
    output = io.BytesIO()
    image.save(output)
    return app.response_class(output.getvalue(), mimetype="image/svg+xml")


def parse_talents(content):
    try:
        dialect = csv.Sniffer().sniff(content[:4096], delimiters=",;")
        reader = csv.DictReader(io.StringIO(content), dialect=dialect)
        if not reader.fieldnames or set(reader.fieldnames) != {"prenom", "nom", "specialite"}:
            raise ValueError("Le CSV doit contenir les colonnes prenom, nom et specialite.")
        entries = []
        for row in reader:
            if None in row:
                raise ValueError("Une ligne du CSV contient trop de colonnes.")
            values = []
            for key, maximum in (("prenom", 80), ("nom", 80), ("specialite", 300)):
                value = row.get(key)
                if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
                    raise ValueError(f"Champ {key} manquant ou trop long.")
                values.append(value.strip())
            entries.append(tuple(values))
        if not entries or len(entries) > 1000:
            raise ValueError("Le CSV doit contenir entre 1 et 1 000 talents.")
    except csv.Error as error:
        raise ValueError("Le fichier doit être un CSV UTF-8 valide.") from error
    return entries


@app.cli.command("import-talents")
@click.argument("fichier", type=click.Path(exists=True, dir_okay=False, readable=True, path_type=Path))
def import_talents(fichier):
    """Remplace les talents par ceux d'un fichier CSV."""
    try:
        entries = parse_talents(fichier.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, ValueError, OSError) as error:
        raise click.ClickException(f"Import impossible : {error}") from error
    click.confirm("Remplacer les talents et remettre tous les scores à zéro ?", abort=True)
    connection = db()
    with connection:
        connection.execute("DELETE FROM discoveries")
        connection.execute("DELETE FROM talents")
        connection.executemany(
            "INSERT INTO talents (first_name, last_name, specialty) VALUES (?, ?, ?)", entries
        )
    click.echo(f"{len(entries)} talents importés.")


@app.cli.command("reset-players")
def reset_players():
    """Supprime les joueurs et leurs scores, sans toucher aux talents."""
    click.confirm("Supprimer tous les joueurs et leurs scores ?", abort=True)
    connection = db()
    with connection:
        connection.execute("DELETE FROM discoveries")
        count = connection.execute("DELETE FROM players").rowcount
    click.echo(f"{count} joueurs supprimés. Les talents sont conservés.")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
