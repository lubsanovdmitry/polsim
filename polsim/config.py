from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel


def _load_env_file(env_path: Path | None = None) -> None:
	path = env_path or Path.cwd() / ".env"
	if not path.exists() or not path.is_file():
		return

	for raw_line in path.read_text().splitlines():
		line = raw_line.strip()
		if not line or line.startswith("#") or "=" not in line:
			continue

		key, value = line.split("=", 1)
		key = key.strip()
		value = value.strip().strip('"').strip("'")
		if key and key not in os.environ:
			os.environ[key] = value


class Settings(BaseModel):
	openrouter_api_key: str | None = None
	openrouter_base_url: str = "https://openrouter.ai/api/v1"
	openrouter_app_name: str = "polsim"
	openrouter_site_url: str | None = None
	openrouter_timeout_seconds: float = 60.0


def load_settings() -> Settings:
	_load_env_file()
	return Settings(
		openrouter_api_key=os.getenv("OPENROUTER_API_KEY"),
		openrouter_base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
		openrouter_app_name=os.getenv("OPENROUTER_APP_NAME", "polsim"),
		openrouter_site_url=os.getenv("OPENROUTER_SITE_URL"),
		openrouter_timeout_seconds=float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "60")),
	)
