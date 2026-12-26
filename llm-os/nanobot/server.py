"""Source and installed-wheel entry point for the loopback API."""

import argparse

import uvicorn

from nanobot.api.application import create_app

__all__ = ["app", "create_app", "main"]

app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the loopback LLM OS API")
    parser.add_argument("--configured", action="store_true", help="Use your nanobot config and its enabled tools")
    args = parser.parse_args()
    uvicorn.run(create_app(configured=True) if args.configured else app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
