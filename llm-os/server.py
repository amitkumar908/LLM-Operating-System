"""Compatibility entry point for python server.py and uvicorn server:app."""

from nanobot.server import app, create_app, main

__all__ = ["app", "create_app", "main"]


if __name__ == "__main__":
    main()
