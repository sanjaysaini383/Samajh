import os
import sys
from pathlib import Path

# Make `app` importable and force the mock provider for every test.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LLM_PROVIDER"] = "mock"
os.environ.pop("ANTHROPIC_API_KEY", None)
