"""Smoke tests with synthetic bytes; no corporate source files are used."""
import os
import tempfile
import unittest

root = tempfile.TemporaryDirectory()
os.environ["FISCALFLOW_ENV"] = "development"
os.environ["FISCALFLOW_DATA_DIR"] = root.name
os.environ.pop("PARCELAMENTOS_DB", None)

from app import app, init_db
from config import BASE_DIR, DB_PATH


class CondominiumIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = app.test_client()

    def test_profiles_and_separation(self):
        response = self.client.get("/api/condominios")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json["profiles"]), 2)
        self.assertNotEqual(str(DB_PATH.parent), str(BASE_DIR))
        self.assertFalse(str(DB_PATH).startswith(str(BASE_DIR)))

    def test_dashboard_empty_without_control(self):
        result = self.client.get("/api/condominios/livus-oriente/painel?ano=2026")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["totals"]["competencias"], 0)
        self.assertEqual(result.json["configurado"], False)

    def test_upload_pdf_deduplicates_by_hash(self):
        from io import BytesIO
        data = {"tipo": "boleto", "arquivo": (BytesIO(b"%PDF-1.4\nsynthetic test only"), "test.pdf")}
        one = self.client.post("/api/condominios/livus-oriente/arquivo", data=data, content_type="multipart/form-data")
        self.assertEqual(one.status_code, 200)
        again = self.client.post("/api/condominios/livus-oriente/arquivo",
            data={"tipo": "boleto", "arquivo": (BytesIO(b"%PDF-1.4\nsynthetic test only"), "test.pdf")},
            content_type="multipart/form-data")
        self.assertTrue(again.json["duplicado"])

    def test_invalid_upload_rejected(self):
        from io import BytesIO
        response = self.client.post("/api/condominios/livus-oriente/arquivo",
            data={"tipo":"boleto","arquivo":(BytesIO(b"not a pdf"),"fake.pdf")},
            content_type="multipart/form-data")
        self.assertEqual(response.status_code, 400)

    def test_fiscal_api_unaffected(self):
        response = self.client.get("/api/state")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["initialized"])


if __name__ == "__main__":
    unittest.main()
