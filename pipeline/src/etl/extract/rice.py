"""Read local CSV source bytes and parse rows; provider downloads are pending."""
import csv
import io
from pathlib import Path

from src.main import PIPELINE_ROOT


def read_rice_file(path=None):
    source = Path(path or PIPELINE_ROOT / "fixtures/rice.csv")
    return source.name, source.read_bytes()


def parse_rice_csv(content):
    return csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
