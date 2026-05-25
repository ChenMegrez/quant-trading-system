"""YAML config loader with environment variable substitution and dot-access."""

import os
import re
from pathlib import Path
import yaml


class DotDict(dict):
    """Dict with dot-access: config.data.fetcher."""

    def __getattr__(self, key):
        if key in self:
            val = self[key]
            return DotDict(val) if isinstance(val, dict) else val
        raise AttributeError(f"Key '{key}' not found")

    def __setattr__(self, key, value):
        self[key] = value

    def get(self, key, default=None):
        val = super().get(key, default)
        if isinstance(val, dict) and not isinstance(val, DotDict):
            return DotDict(val)
        return val


class Config:
    """Loads YAML configs with ${ENV_VAR} substitution."""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self._data: dict = {}
        self.load_all()

    def load_all(self):
        for f in sorted(self.config_dir.glob("*.yaml")):
            with open(f, encoding="utf-8") as fh:
                raw = fh.read()
            raw = self._substitute_env(raw)
            loaded = yaml.safe_load(raw)
            if loaded:
                self._data.update(loaded)

    @staticmethod
    def _substitute_env(text: str) -> str:
        def _replacer(match):
            var_expr = match.group(1)
            if ":-" in var_expr:
                var, default = var_expr.split(":-", 1)
                return os.environ.get(var.strip(), default.strip())
            return os.environ.get(var_expr, "")

        return re.sub(r"\$\{([^}]+)\}", _replacer, text)

    def __getattr__(self, key):
        if key in self._data:
            val = self._data[key]
            return DotDict(val) if isinstance(val, dict) else val
        raise AttributeError(f"Config key '{key}' not found")

    def __getitem__(self, key):
        return self.__getattr__(key)


_config_instance: Config | None = None


def load_config(config_dir: str = "config") -> Config:
    global _config_instance
    if _config_instance is None:
        _config_instance = Config(config_dir)
    return _config_instance


def reload_config(config_dir: str = "config") -> Config:
    global _config_instance
    _config_instance = Config(config_dir)
    return _config_instance
