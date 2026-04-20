import os
import sys

import uvicorn

from beatbuddy.api.main import app


def main() -> None:
    port = int(os.environ.get("BEATBUDDY_PORT", 8000))
    print(f"Starting BeatBuddy Backend on port {port}...", file=sys.stderr)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
