from __future__ import annotations

from dataclasses import dataclass, replace
import os
from pathlib import Path
from typing import Any

from langchain_openai import ChatOpenAI
import yaml


class ModelConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class ModelSpec:
    profile_name: str
    base_url: str
    api_key_env: str
    model: str
    temperature: float = 0.3
    timeout_seconds: float = 45
    max_retries: int = 2


class ModelRegistry:
    def __init__(self, default_profile: str, profiles: dict[str, ModelSpec]) -> None:
        if default_profile not in profiles:
            raise ModelConfigurationError(f"默认模型配置不存在: {default_profile}")
        self.default_profile = default_profile
        self.profiles = profiles

    @classmethod
    def from_yaml(cls, path: str | Path) -> "ModelRegistry":
        config_path = Path(path)
        payload = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        raw_profiles: dict[str, dict[str, Any]] = payload.get("profiles", {})
        profiles = {
            name: ModelSpec(
                profile_name=name,
                base_url=str(values.get("base_url", "")).strip(),
                api_key_env=str(values.get("api_key_env", "OPENAI_API_KEY")).strip(),
                model=str(values.get("model", "")).strip(),
                temperature=float(values.get("temperature", 0.3)),
                timeout_seconds=float(values.get("timeout_seconds", 45)),
                max_retries=int(values.get("max_retries", 2)),
            )
            for name, values in raw_profiles.items()
        }
        return cls(str(payload.get("default_profile", "default")), profiles)

    def resolve(self, profile_name: str | None, model_override: str | None) -> ModelSpec:
        selected_name = profile_name or self.default_profile
        if selected_name not in self.profiles:
            selected_name = self.default_profile
        spec = self.profiles[selected_name]
        if model_override and model_override.strip():
            spec = replace(spec, model=model_override.strip())
        return spec

    def public_profiles(self) -> list[dict[str, Any]]:
        return [
            {
                "name": name,
                "model": spec.model,
                "base_url": spec.base_url,
                "is_default": name == self.default_profile,
            }
            for name, spec in self.profiles.items()
        ]


class ModelFactory:
    def __init__(self, registry: ModelRegistry) -> None:
        self.registry = registry

    def create(
        self,
        profile_name: str | None = None,
        model_override: str | None = None,
    ) -> ChatOpenAI:
        spec = self.registry.resolve(profile_name, model_override)
        api_key = os.getenv(spec.api_key_env, "").strip()
        if not api_key:
            raise ModelConfigurationError(
                f"模型配置 {spec.profile_name} 缺少环境变量 {spec.api_key_env}"
            )
        if not spec.model:
            raise ModelConfigurationError(f"模型配置 {spec.profile_name} 未设置 model")
        return ChatOpenAI(
            model=spec.model,
            base_url=spec.base_url or None,
            api_key=api_key,
            temperature=spec.temperature,
            timeout=spec.timeout_seconds,
            max_retries=spec.max_retries,
        )
