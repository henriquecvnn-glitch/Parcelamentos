import importlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

class ConfigTests(unittest.TestCase):
    def test_development_and_production_are_separate(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.dict(os.environ, {"FISCALFLOW_ENV":"development","FISCALFLOW_DATA_DIR":root}, clear=False):
                os.environ.pop("PARCELAMENTOS_DB",None)
                import config
                importlib.reload(config)
                dev = Path(os.environ["PARCELAMENTOS_DB"])
            with patch.dict(os.environ, {"FISCALFLOW_ENV":"production","FISCALFLOW_DATA_DIR":root}, clear=False):
                os.environ.pop("PARCELAMENTOS_DB",None)
                importlib.reload(config)
                prod = Path(os.environ["PARCELAMENTOS_DB"])
            self.assertNotEqual(dev, prod)
            self.assertEqual(dev.parent.name, "development")
            self.assertEqual(prod.parent.name, "production")
