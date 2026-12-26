"""Configuration loading utilities."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from nanobot.config.schema import Config
from nanobot.config.secrets import MARKER, SECTIONS, seal, unseal


def get_config_path() -> Path:
    """Get the default configuration file path."""
    return Path.home() / ".nanobot" / "config.json"


def get_data_dir() -> Path:
    """Get the nanobot data directory."""
    from nanobot.utils.helpers import get_data_path
    return get_data_path()


def load_config(config_path: Path | None = None, *, strict: bool = False) -> Config:
    """
    Load configuration from file or create default.

    Args:
        config_path: Optional path to config file. Uses default if not provided.

    Returns:
        Loaded configuration object.
    """
    path = config_path or get_config_path()

    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            plain_sections = {s for s in SECTIONS if isinstance(data.get(s), dict) and MARKER not in data[s]}
            data = _migrate_config(unseal(data))
            config = Config.model_validate(data, extra="forbid" if strict else None)
            defaults = Config.model_construct()  # Schema defaults, independent of the process environment.
            config._migration_required = any(
                type(getattr(defaults, s)).model_validate(data[s]) != getattr(defaults, s) for s in plain_sections
            )
            return config
        except (ValueError, TypeError, AttributeError):
            if strict:
                raise ValueError("Invalid configuration file") from None
            print("Warning: Invalid configuration file")
            print("Using default configuration.")

    return Config()


def save_config(config: Config, config_path: Path | None = None) -> None:
    """
    Save configuration to file.

    Args:
        config: Configuration to save.
        config_path: Optional path to save to. Uses default if not provided.
    """
    path = config_path or get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    data = seal(config.model_dump(by_alias=True), Config.model_construct().model_dump(by_alias=True))

    staging = None
    try:
        with NamedTemporaryFile("w", dir=path.parent, prefix=".settings-", suffix=".tmp",
                                encoding="utf-8", delete=False) as file:
            staging = Path(file.name)
            json.dump(data, file, indent=2, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        os.replace(staging, path)
    finally:
        if staging is not None:
            staging.unlink(missing_ok=True)


def _migrate_config(data: dict) -> dict:
    """Migrate old config formats to current."""
    # Move tools.exec.restrictToWorkspace → tools.restrictToWorkspace
    tools = data.get("tools", {})
    exec_cfg = tools.get("exec", {})
    if "restrictToWorkspace" in exec_cfg and "restrictToWorkspace" not in tools:
        tools["restrictToWorkspace"] = exec_cfg.pop("restrictToWorkspace")
    return data
