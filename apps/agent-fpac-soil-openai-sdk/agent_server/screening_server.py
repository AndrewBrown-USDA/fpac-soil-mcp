"""Lightweight local HTTP service for model-free AOI screening."""

import argparse
import os

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Create an app exposing only the map panel's AOI screening route."""
    from agent_server.config import local_dev_enabled

    if not local_dev_enabled():
        raise RuntimeError("The screening service requires FPAC_LOCAL_DEV=1.")

    from agent_server.geo_routes import register_screening_route

    app = FastAPI()
    register_screening_route(app)
    return app


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the model-free AOI screening API")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    os.environ["FPAC_LOCAL_DEV"] = "1"
    from agent_server.config import McpServerLookupError, fpac_mcp_url

    try:
        fpac_mcp_url()
    except McpServerLookupError as exc:
        print(f"ERROR: {exc}")
        return 2

    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
