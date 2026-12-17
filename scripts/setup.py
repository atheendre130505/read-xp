"""One-time setup. Run from the read-xp folder:   .venv\\Scripts\\python scripts\\setup.py

1. reads your free Gemini API key from .env (GEMINI_API_KEY=..., https://aistudio.google.com/apikey);
2. stores it as a GitHub Actions secret (via the gh CLI you are already logged in to);
3. writes setup.env (git-ignored);
4. starts the first issue build.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "atheendre130505/read-xp"


def gh(*args, input_text=None):
    return subprocess.run(["gh", *args], input=input_text, text=True, capture_output=True, check=True).stdout


def main():
    env_path = ROOT / "setup.env"
    old = dict(line.split("=", 1) for line in env_path.read_text().splitlines() if "=" in line) if env_path.exists() else {}
    dot = ROOT / ".env"
    found = dict(l.split("=", 1) for l in dot.read_text().splitlines() if "=" in l and not l.startswith("#")) if dot.exists() else {}
    key = found.get("GEMINI_API_KEY", "").strip() or old.get("GEMINI_API_KEY", "")
    groq = found.get("GROQ_API_KEY", "").strip() or old.get("GROQ_API_KEY", "")
    sync = found.get("SYNC_TOKEN", "").strip() or old.get("SYNC_TOKEN", "")   # GitHub token for read-xp-sync only
    if not key and not groq:
        sys.exit("Put a key in .env first: GROQ_API_KEY=... and/or GEMINI_API_KEY=...")
    if key:
        gh("secret", "set", "GEMINI_API_KEY", "--repo", REPO, input_text=key)
    if groq:
        gh("secret", "set", "GROQ_API_KEY", "--repo", REPO, input_text=groq)
    print("✓ GitHub secrets set")

    env_path.write_text(f"# private — git-ignored\nGEMINI_API_KEY={key}\nGROQ_API_KEY={groq}\nSYNC_TOKEN={sync}\n")

    if "--no-run" not in sys.argv:
        gh("workflow", "run", "daily.yml", "--repo", REPO)
        print("✓ first issue is being written (about 15-25 min): https://github.com/" + REPO + "/actions")


if __name__ == "__main__":
    main()
