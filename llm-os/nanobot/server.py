"""Source and installed-wheel entry point for the loopback API."""

import argparse

import uvicorn

from nanobot.api.application import create_app

__all__ = ["app", "create_app", "main"]

app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the loopback LLM OS API")
    parser.add_argument("--configured", action="store_true", help="Use your nanobot config and its enabled tools")
    parser.add_argument("--rehearsal", action="store_true", help="Start a disposable file approval workspace")
    parser.add_argument('--rehearsal-id', help='Resume an app-created temporary rehearsal by UUID')
    args = parser.parse_args()
    # Bound transport draining so a disconnected Windows client cannot prevent lifespan cleanup.
    uvicorn.run(create_app(configured=args.configured, rehearsal=args.rehearsal, rehearsal_id=args.rehearsal_id),
                host="127.0.0.1", port=8000, access_log=False, proxy_headers=False, timeout_graceful_shutdown=30)


if __name__ == "__main__":
    main()
