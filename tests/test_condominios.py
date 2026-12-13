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


    def test_summary_distinguishes_review_from_confirmed_payable(self):
        from condominios import _summarize
        items=[
            dict(unidade="A1",competencia="2026-06",valor=100,status="Revisar",responsavel="Construtora",alerta="Sem boleto",fora_controle=False),
            dict(unidade="A2",competencia="2026-06",valor=200,status="Em aberto confirmado",responsavel="Construtora",alerta="",fora_controle=False),
            dict(unidade="A3",competencia="2026-06",valor=300,status="Em aberto confirmado",responsavel="Proprietário",alerta="",fora_controle=False),
            dict(unidade="A4",competencia="2026-06",valor=400,status="Pago confirmado",responsavel="Construtora",alerta="Quitado",fora_controle=False),
            dict(unidade="A5",competencia="2026-06",valor=999,status="Revisar",responsavel="Construtora",alerta="Competência fora da planilha de controle",fora_controle=True),
        ]
        totals=_summarize(items,[])
        self.assertEqual(totals["valor_a_pagar_confirmado"],200)
        self.assertEqual(totals["valor_a_conciliar"],400)
        self.assertEqual(totals["valor_quitado"],400)
        self.assertEqual(totals["excecoes"],1)
        self.assertEqual(totals["valor_pendente"],600)

    def test_backup_download_and_manifest_are_local(self):
        from io import BytesIO
        import zipfile
        self.client.post("/api/condominios/livus-barena/arquivo",
            data={"tipo":"boleto","arquivo":(BytesIO(b"%PDF-1.4"+bytes([10])+b"backup test only"),"synthetic.pdf")},
            content_type="multipart/form-data")
        created=self.client.post("/api/condominios/livus-barena/backup")
        self.assertEqual(created.status_code,200)
        name=created.json["arquivo"]
        downloaded=self.client.get("/api/condominios/livus-barena/backups/"+name)
        self.assertEqual(downloaded.status_code,200)
        with zipfile.ZipFile(BytesIO(downloaded.data)) as zip_file:
            self.assertIn("manifest.json",zip_file.namelist())
            self.assertTrue(any(x.startswith("Recebidos/Manual/") for x in zip_file.namelist()))

    def test_invalid_decision_does_not_create_records(self):
        result=self.client.post("/api/condominios/livus-oriente/decisao",
            json={"unidade":"A999","competencia":"2026-11","status":"Pago confirmado","justificativa":"comprovante comprovado"})
        self.assertEqual(result.status_code,400)

    def test_uploaded_spreadsheet_not_overwritten_silently(self):
        from io import BytesIO
        from openpyxl import Workbook
        def upload(replace=False):
            wb=Workbook()
            wb.active.title="Taxa condominial"
            wb.active.append(["Unidades","junho"])
            wb.active.append([1,100])
            output=BytesIO()
            wb.save(output)
            output.seek(0)
            return self.client.post("/api/condominios/livus-barena/arquivo",
                data={"tipo":"controle","arquivo":(output,"synthetic.xlsx"),"substituir":"sim" if replace else "nao"},
                content_type="multipart/form-data")
        self.assertEqual(upload().status_code,200)
        self.assertEqual(upload().status_code,400)
        self.assertEqual(upload(replace=True).status_code,200)

    def test_corrupted_spreadsheet_is_rejected(self):
        from io import BytesIO
        response=self.client.post("/api/condominios/livus-oriente/arquivo",
            data={"tipo":"controle","arquivo":(BytesIO(bytes([80,75,3,4])+b"broken"),"broken.xlsx")},
            content_type="multipart/form-data")
        self.assertEqual(response.status_code,400)


if __name__ == "__main__":
    unittest.main()
