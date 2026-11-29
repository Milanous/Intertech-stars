import io
import os
import tempfile
import unittest


temporary_directory = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = os.path.join(temporary_directory.name, "test.sqlite3")
os.environ["ADMIN_PASSWORD"] = "test-admin"
os.environ["PUBLIC_URL"] = "https://example.test"

from app import app, db, init_db, matches_name


class GameTests(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            connection = db()
            connection.executescript(
                "DELETE FROM discoveries; DELETE FROM players; DELETE FROM talents; "
                "DELETE FROM settings;"
            )
            connection.commit()
        init_db()
        self.client = app.test_client()

    def make_player(self, name="Curieux"):
        response = self.client.post("/api/players", json={"nickname": name})
        self.assertEqual(response.status_code, 201)
        return {"X-Player-Token": response.json["token"]}

    def test_name_matching(self):
        self.assertTrue(matches_name("Lea Martin", "Léa", "Martin"))
        self.assertTrue(matches_name("Léa Martim", "Léa", "Martin"))
        self.assertTrue(matches_name("Martin Léa", "Léa", "Martin"))
        self.assertFalse(matches_name("Léa", "Léa", "Martin"))
        self.assertFalse(matches_name("Léa Dupont", "Léa", "Martin"))
        self.assertFalse(matches_name("Li Li", "Li", "Lu"))

    def test_discovery_and_score_are_unique_and_names_stay_private(self):
        headers = self.make_player()
        talents = self.client.get("/api/talents", headers=headers).json
        self.assertNotIn("first_name", talents[0])
        self.assertNotIn("last_name", talents[0])
        talent_id = talents[0]["id"]
        url = f"/api/talents/{talent_id}/guess"
        self.assertFalse(self.client.post(url, json={"name": "Léa Dupont"}, headers=headers).json["correct"])
        self.assertTrue(self.client.post(url, json={"name": "Lea Martim"}, headers=headers).json["correct"])
        self.assertTrue(self.client.post(url, json={"name": "Lea Martin"}, headers=headers).json["already_found"])
        self.assertTrue(self.client.get("/api/talents", headers=headers).json[0]["found"])
        self.assertEqual(self.client.get("/api/leaderboard").json[0]["score"], 1)

    def test_import_requires_password_and_invalid_csv_preserves_scores(self):
        headers = self.make_player()
        talent_id = self.client.get("/api/talents").json[0]["id"]
        self.client.post(f"/api/talents/{talent_id}/guess", json={"name": "Lea Martin"}, headers=headers)
        response = self.client.post("/api/admin/import", data={"file": (io.BytesIO(b"bad"), "test.csv")})
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            "/api/admin/import", headers={"X-Admin-Password": "test-admin"},
            data={"file": (io.BytesIO(b"prenom,nom,specialite\nAlice,,Test"), "test.csv")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/leaderboard").json[0]["score"], 1)
        self.assertEqual(len(self.client.get("/api/talents").json), 12)

    def test_import_replaces_talents_and_resets_scores(self):
        headers = self.make_player()
        old_id = self.client.get("/api/talents").json[0]["id"]
        self.client.post(f"/api/talents/{old_id}/guess", json={"name": "Lea Martin"}, headers=headers)
        response = self.client.post(
            "/api/admin/import", headers={"X-Admin-Password": "test-admin"},
            data={"file": (io.BytesIO("prenom;nom;specialite\nZoé;Durand;Aime les robots\n".encode()), "test.csv")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["imported"], 1)
        self.assertEqual(self.client.get("/api/leaderboard").json[0]["score"], 0)
        new_talent = self.client.get("/api/talents", headers=headers).json[0]
        self.assertNotEqual(new_talent["id"], old_id)
        self.assertFalse(new_talent["found"])
        self.assertEqual(self.client.post(f"/api/talents/{old_id}/guess", json={"name": "Lea Martin"}, headers=headers).status_code, 404)

    def test_qr_is_svg_and_uses_public_url(self):
        import qrcode
        import qrcode.image.svg

        expected = io.BytesIO()
        qrcode.make("https://example.test/play", image_factory=qrcode.image.svg.SvgPathImage).save(expected)
        response = self.client.get("/api/qr", base_url="http://internal.test")
        self.assertEqual(response.mimetype, "image/svg+xml")
        self.assertEqual(response.data, expected.getvalue())

    def test_display_and_player_are_separate_pages(self):
        display = self.client.get("/")
        play = self.client.get("/play")
        self.assertIn(b'id="leaderboard-list"', display.data)
        self.assertIn(b'src="/api/qr"', display.data)
        self.assertNotIn(b'id="talent-list"', display.data)
        self.assertIn(b'id="talent-list"', play.data)
        self.assertNotIn(b'id="leaderboard-list"', play.data)
        self.assertEqual(self.client.get("/?play=1").location, "/play")
        display.close()
        play.close()


if __name__ == "__main__":
    unittest.main()
