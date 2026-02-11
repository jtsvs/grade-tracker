# src/config.py
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional

from pydantic import BaseModel, ValidationError, Field

from src.exceptions import ConfigError

class ItemConfig(BaseModel):
    """Configuration schema for a single grading item."""
    default_score: float
    note_options: List[str]

class AppConfig(BaseModel):
    """Overall application configuration schema."""
    items: Dict[str, ItemConfig]
    course_name: str
    semester: str
    scoring_strategy: str

CONFIG_FILE_PATH = Path(__file__).parent.parent / "configs" / "items.yaml"

_app_config: Optional[AppConfig] = None

def load_config(config_path: Path = CONFIG_FILE_PATH) -> AppConfig:
    """Loads and validates the application configuration from a YAML file."""
    global _app_config
    if _app_config is not None:
        return _app_config

    if not config_path.exists():
        raise ConfigError(f"Config file not found at {config_path}")

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)
        _app_config = AppConfig(**config_data)
        return _app_config
    except FileNotFoundError as e:
        raise ConfigError(f"Config file not found: {e}") from e
    except yaml.YAMLError as e:
        raise ConfigError(f"Error parsing YAML config file: {e}") from e
    except ValidationError as e:
        raise ConfigError(f"Config validation error: {e}") from e
    except Exception as e:
        raise ConfigError(f"An unexpected error occurred while loading config: {e}") from e

def get_config() -> AppConfig:
    """Returns the loaded application configuration."""
    if _app_config is None:
        return load_config()
    return _app_config

def get_item_config(item_name: str) -> ItemConfig:
    """Retrieves configuration for a specific item."""
    config = get_config()
    if item_name not in config.items:
        raise ConfigError(f"Item '{item_name}' not found in configuration.")
    return config.items[item_name]
