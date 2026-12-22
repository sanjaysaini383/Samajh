import os
import sys
from pathlib import Path

# Make `app` importable and force the mock provider for every test.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LLM_PROVIDER"] = "mock"
os.environ.pop("ANTHROPIC_API_KEY", None)

# psycopg's async connection cannot run on Windows' default ProactorEventLoop. uvicorn picks a
# selector loop on Windows by itself; the tests have to do the same when they run on Postgres.
if sys.platform == "win32" and os.environ.get("SAMAJH_TEST_DATABASE_URL"):
    import asyncio

    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
