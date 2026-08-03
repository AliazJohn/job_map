import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, YamlConfigSettingsSource, SettingsConfigDict


class AppSettings(BaseSettings):
    title: str = Field(default="ESCO Talent Intelligence Platform")
    version: str = Field(default="0.1.0")


class GraphSettings(BaseSettings):
    graph_backend: str = Field(default="networkx")  # networkx or neo4j
    # neo4j specific settings could be added later


class LLMSettings(BaseSettings):
    llm_model: str = Field(default="gpt-4o-mini")
    # The API key is pulled from the environment at runtime
    openai_api_key: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))


class ServerSettings(BaseSettings):
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)


class LoggingSettings(BaseSettings):
    level: str = Field(default="INFO")
    format: str = Field(default="%(asctime)s - %(name)s - %(level)s - %(message)s")


_YAML_CONFIG_PATH = Path(__file__).parents[2] / "app" / "config" / "settings.yaml"
_ENV_FILE_PATH    = Path(__file__).parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",           # silently ignore unknown keys from .env / yaml
    )

    app: AppSettings = Field(default_factory=AppSettings)
    graph_backend: str = Field(default="networkx")
    esco_dataset_path: str = Field(default="")
    llm_model: str = Field(default="gpt-4o-mini")
    openai_api_key: str = Field(default="")
    server: ServerSettings = Field(default_factory=ServerSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Priority: explicit env vars > .env file > settings.yaml > secrets
        sources: list[PydanticBaseSettingsSource] = [init_settings, env_settings, dotenv_settings]
        if _YAML_CONFIG_PATH.is_file():
            sources.append(YamlConfigSettingsSource(settings_cls, yaml_file=_YAML_CONFIG_PATH))
        sources.append(file_secret_settings)
        return tuple(sources)


# Instantiate a singleton for the whole application
settings = Settings()
