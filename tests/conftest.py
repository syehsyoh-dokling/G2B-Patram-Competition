"""No test sees a real key: the folder of the keys is an empty one."""
import os
import tempfile

os.environ["G2B_KEYS"] = tempfile.mkdtemp(prefix="g2b_no_keys_")
for name in ("PATRAM_API_KEY", "AIRWALLEX_CLIENT_ID", "AIRWALLEX_API_KEY", "AIRWALLEX_BASE_URL"):
    os.environ.pop(name, None)
