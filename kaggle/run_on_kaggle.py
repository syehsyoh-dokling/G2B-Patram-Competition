"""Kaggle kernel entry point (GPU T4 x2, internet on).

Pushed by run_kaggle.ps1. It finds the code bundle attached as a private dataset,
installs the pinned libraries, loads Patram 1.5 in FP16 split over both T4s, and
runs track3/run_trust.py (GST invoices, main result) and patram_orch/run_eval.py. Results land in /kaggle/working/results (download with
`kaggle kernels output`).

Before the first real run, the Kaggle account needs a secret named HF_TOKEN
(a Hugging Face token whose account was granted access to bharatgenai/Patram1.5-7B),
attached to this notebook in the Kaggle editor under Add-ons > Secrets.
"""
import glob
import os
import shutil
import subprocess
import sys
import time
import zipfile

# ---- Run settings (edit, then push again) ------------------------------------
LIMIT = 0             # pages per set; 12 for a quick check of prompts and timing, 0 = all
TOTAL_HOURS = 6       # the whole run ends by then, so that a small GPU quota cannot cut it off and lose the results
TRACK4_HOURS = 1.5    # of these at most, for Track 4; it runs first
MAX_HOURS = 5         # start no new page after this; the pages already read are still scored
RUN_TRACK4 = True     # speed, cost and accuracy on the same 36 bills, one page at a time; the run of 25 Dec 2026 had 8-bit and batches too
TRACK4_PRECISIONS = ["nf4", "fp16"]
RUN_TRACK3 = False    # GST invoices, a status for every field; measured through the hosted API on 23 Dec 2026
RUN_CORD = True       # public benchmark CORD-v2: 10 validation and 100 test receipts, about two hours
RUN_SAMPLES = False   # done on 25 Dec 2026: Tracks 1, 2 and 3 on the open weights: 10 trucks, 40 saved questions, 10 invoices, up to 3 hours
RUN_HELPERS = False   # done on 25 Dec 2026: Track 2: Param 2 Embedding (accept its terms on Hugging Face first) and an open Hindi translator, minutes
RUN_BEAMS = False     # beam problems: off, Patram's JSON did not fit the contract in the run of 22 Dec 2026
RUN_BASELINE = True   # also score "Patram alone" on the same items
RUN_TATDQA = False    # True once a TAT-DQA dev folder is attached as a dataset
RUN_TRACK1 = False    # Track 1 version of the same invoices; RUN_TRACK3 already reads them
TATDQA_GLOB = "/kaggle/input/*tat*dqa*"
EXPECT_BUILD = ""     # filled in by run_kaggle.ps1; must equal the file BUILD_ID in the code bundle
# -----------------------------------------------------------------------------

WORK = "/kaggle/working"
REPO = "/tmp/repo"  # outside the output folder
START = time.time()


def sh(cmd, **kw):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def left(most=99.0):
    """Seconds until the run has to end."""
    return max(1, min(3600 * most, START + 3600 * TOTAL_HOURS - time.time()))


def part(name, cmd, most=99.0):
    """One part of the run. It never stops the others; its results stay even if its time is up."""
    try:
        code = subprocess.run(cmd, cwd=REPO, timeout=left(most)).returncode
    except subprocess.TimeoutExpired:
        code = "time is up"
    print(f"PART {name} {'OK' if code == 0 else 'FAILED'} ({code}) after {(time.time() - START) / 3600:.2f} h", flush=True)
    return [name] * (code != 0)


def find_code():
    zips = glob.glob("/kaggle/input/**/code.zip", recursive=True)
    if zips:
        with zipfile.ZipFile(zips[0]) as z:
            z.extractall(REPO)
        return
    pk = glob.glob("/kaggle/input/**/patram_orch", recursive=True)  # Kaggle may unzip the bundle itself
    if pk:
        shutil.copytree(os.path.dirname(pk[0]), REPO, dirs_exist_ok=True)
        return
    sys.exit("Code bundle not found under /kaggle/input. Was the code dataset attached?")


def check_build():
    """Kaggle can still attach the previous version of the dataset just after an upload."""
    f = os.path.join(REPO, "BUILD_ID")
    got = open(f, encoding="utf-8").read().strip() if os.path.exists(f) else "none"
    print(f"code bundle {got}", flush=True)
    if EXPECT_BUILD and got != EXPECT_BUILD:
        sys.exit(f"Old code bundle: found {got}, expected {EXPECT_BUILD}. In the editor, update the dataset to its latest version and run again.")


def check_gpus():
    import torch

    n = torch.cuda.device_count()
    mems = [torch.cuda.get_device_properties(i).total_memory / 2**30 for i in range(n)]
    print(f"GPUs: {n} {[torch.cuda.get_device_name(i) for i in range(n)]} memory GiB {[round(m, 1) for m in mems]}")
    if sum(mems) < 28:
        sys.exit("Need about 20 GB+ of GPU memory in total (GPU T4 x2). Set the accelerator to GPU T4 x2.")


def hf_login():
    try:
        from kaggle_secrets import UserSecretsClient

        token = UserSecretsClient().get_secret("HF_TOKEN")
    except Exception as e:  # also when the internet is off: secrets are fetched over it
        sys.exit(f"Could not fetch the Kaggle secret HF_TOKEN ({type(e).__name__}). Check in the notebook editor: "
                 "Internet is On, and HF_TOKEN is ticked under Add-ons > Secrets.")
    if not token:
        sys.exit("The Kaggle secret HF_TOKEN is empty. Set it in the notebook editor: Add-ons > Secrets.")
    os.environ["HF_TOKEN"] = token  # never printed


def samples(python, out, fake=False):
    """Tracks 1, 2 and 3 with the open weights behind a local address. Returns the names of the parts that failed."""
    import urllib.request

    url, bad = "http://127.0.0.1:8377/v1", []
    log = open(f"{out}_server.log", "w")
    server = subprocess.Popen([python, "kaggle/open_weights_server.py", *(["--fake"] if fake else [])], cwd=REPO, stdout=log, stderr=log)
    try:
        for _ in range(360):  # the model loads for some minutes; at most one hour
            if server.poll() is not None:
                break
            try:
                urllib.request.urlopen(url + "/models", timeout=5)
                break
            except OSError:
                time.sleep(1 if fake else 10)
        if server.poll() is not None:
            print(open(f"{out}_server.log").read()[-3000:], flush=True)
            return ["open weights server"]
        n = "1" if fake else "10"
        parts = {
            "track3": ["track3/run_trust.py", "--reader", "vllm", "--base-url", url, "--model", "auto", "--sets", "fresh5", "--limit", n, "--max-hours", "1.5"],
            "track1": ["track1/dispatch/run_cases.py", "--set", "final", "--limit", n, "--base-url", url, "--workers", "1"],
            "track2": ["kaggle/track2_open_models.py", "same", "--base-url", url, *(["--reads", "1", "--answers", "1"] if fake else [])],
        }
        for name, cmd in parts.items():
            os.makedirs(f"{out}/{name}", exist_ok=True)
            bad += part(f"open weights {name}", [python, *cmd, "--out", f"{out}/{name}"])
    finally:
        server.terminate()
        server.wait()
        log.close()
    return bad


def main():
    hf_login()  # first, so that a run without the token costs no GPU time
    check_gpus()
    find_code()
    check_build()
    failed = []
    sh([sys.executable, "-m", "pip", "install", "-q", "-r", f"{REPO}/requirements.txt"])
    # Code and libraries with pretend answers, before any GPU hour is spent.
    sh([sys.executable, "track3/run_trust.py", "--reader", "mock", "--limit", "12", "--reuse", "track3/saved_reads",
        "--out", "/tmp/smoke"], cwd=REPO)
    if RUN_TRACK4:
        sh([sys.executable, "track4/bench_gpu.py", "--fake", "--n", "4", "--out", "/tmp/smoke4"], cwd=REPO)
    if RUN_CORD:  # download, parquet and labels, before any GPU hour is spent
        for split in ("dev", "test"):
            sh([sys.executable, "track3/run_cord.py", "--split", split, "--load-only"], cwd=REPO)
    if RUN_SAMPLES:  # the whole way with a server that answers "null"
        bad = samples(sys.executable, "/tmp/smoke_open", fake=True)
        if bad:
            sys.exit(f"Smoke test of the samples failed: {bad}")
    if RUN_HELPERS:
        sh([sys.executable, "kaggle/track2_open_models.py", "check", "--out", "/tmp/smoke_t2"], cwd=REPO)
    print("SMOKE TEST OK (mock reader)", flush=True)
    common = ["--reader", "hf", "--dtype", "float16", "--out", f"{WORK}/results"]
    if LIMIT:
        common += ["--limit", str(LIMIT)]
    if not RUN_BASELINE:
        common.append("--no-baseline")
    if RUN_TRACK4:
        sh([sys.executable, "-m", "pip", "install", "-q", "bitsandbytes==0.51.0"])
        # check=False: if one precision fails, the CORD-v2 run below must still start.
        failed += part("track4", [sys.executable, "track4/bench_gpu.py", "--max-hours", str(TRACK4_HOURS), "--precisions", *TRACK4_PRECISIONS, "--out", f"{WORK}/results/track4",
                                  *(["--n", str(LIMIT)] if LIMIT else [])], TRACK4_HOURS + 0.4)
    if RUN_HELPERS:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "sentencepiece", "sacremoses"])
        failed += part("track2 helpers", [sys.executable, "kaggle/track2_open_models.py", "helpers", "--out", f"{WORK}/results/track2"], 0.4)
    if RUN_TRACK3:
        sh([sys.executable, "track3/run_trust.py", "--reader", "hf", "--dtype", "float16", "--limit", str(LIMIT),
            "--max-hours", str(MAX_HOURS), "--reuse", "track3/saved_reads", "--out", f"{WORK}/results/track3"], cwd=REPO)
    if RUN_CORD:
        # At 35 s per read (measured on 22 Dec) 100 receipts take about 2 hours; 4 leaves room.
        for split, hours in (("dev", "1"), ("test", "4")):
            failed += part(f"cord {split}", [sys.executable, "track3/run_cord.py", "--reader", "hf", "--dtype", "float16", "--split", split,
                                             "--limit", str(LIMIT), "--max-hours", hours, "--out", f"{WORK}/results/cord"])
    if RUN_SAMPLES:
        failed += samples(sys.executable, f"{WORK}/results/open")
    if RUN_BEAMS:
        sh([sys.executable, "data/make_synthetic_beams.py", "--n", "60", "--out", "data/synthetic_beams"], cwd=REPO)
        sh([sys.executable, "-m", "patram_orch.run_eval", "--dataset", "synthetic_beams", "--data-dir", "data/synthetic_beams",
            *common], cwd=REPO)
    if RUN_TATDQA:
        dirs = glob.glob(TATDQA_GLOB)
        if not dirs:
            sys.exit(f"RUN_TATDQA is on but nothing matches {TATDQA_GLOB}")
        # TAT-DQA input is read-only; copy so rendered page images can be cached.
        shutil.copytree(dirs[0], f"{WORK}/tatdqa", dirs_exist_ok=True)
        sh([sys.executable, "-m", "patram_orch.run_eval", "--dataset", "tatdqa", "--data-dir", f"{WORK}/tatdqa", *common], cwd=REPO)
    if RUN_TRACK1:
        t1 = [sys.executable, "track1/run_reference.py", "--reader", "hf", "--dtype", "float16",
              "--out", f"{WORK}/results/track1"]
        if not RUN_BASELINE:
            t1.append("--no-baseline")
        sh(t1, cwd=REPO)
    shutil.rmtree(REPO, ignore_errors=True)  # keep only results in the output
    print("Done. Results in /kaggle/working/results")
    if failed:
        sys.exit("These parts failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
