"""An answer that hits the length limit ends inside a table."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from t2 import reading  # noqa: E402


def test_table_without_an_end_is_still_read():
    text = "Before\n\n<table><tr><th>Item</th><th>Fee</th></tr><tr><td>Copy</td><td>45</td></tr><tr><td>Se"
    assert "45" in " ".join(reading.pieces("md", text))


def test_text_after_a_whole_table_is_kept():
    text = "<table><tr><td>Copy</td><td>45</td></tr></table>\n\nAfter"
    assert "After" in " ".join(reading.pieces("md", text))
