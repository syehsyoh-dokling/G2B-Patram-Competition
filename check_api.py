"""Try a hosted Patram server: list its models, then read one synthetic invoice.

  python check_api.py https://HOST/v1            # names of the models
  python check_api.py https://HOST/v1 MODEL      # also reads one page and shows the time

The key is read from PATRAM_API_KEY or the file suite/data/keys/PATRAM_API_KEY and is never shown.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "track1")]
from patram_orch.reader import PatramOpenAI  # noqa: E402
import run_reference as ref  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
r = PatramOpenAI(base_url=sys.argv[1], model_id=sys.argv[2] if len(sys.argv) > 2 else "")
if not r.model_id:
    print("models:", ", ".join(m.id for m in r.client.models.list().data))
else:
    t = time.time()
    text = r._chat(str(ROOT / "track1/cases/pages/inv_001.png"), ref.extract_prompt("A"), schema=False)
    print(f"{time.time() - t:.1f} s, valid JSON: {ref.first_object(text) is not None}\n{text[:1500]}")
