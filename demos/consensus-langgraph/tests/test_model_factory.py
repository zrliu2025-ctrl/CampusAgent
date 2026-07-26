import yaml
from pathlib import Path

from app.agents.model_factory import ModelFactory, ModelRegistry


def write_config(tmp_path):
    path = tmp_path / "models.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "default_profile": "default",
                "profiles": {
                    "default": {
                        "base_url": "https://default.example/v1",
                        "api_key_env": "DEFAULT_KEY",
                        "model": "default-model",
                    },
                    "fast": {
                        "base_url": "https://fast.example/v1",
                        "api_key_env": "FAST_KEY",
                        "model": "fast-model",
                    },
                },
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return path


def test_agent_model_override_wins_over_profile_and_default(tmp_path):
    registry = ModelRegistry.from_yaml(write_config(tmp_path))

    spec = registry.resolve(profile_name="fast", model_override="qwen2.5-7b")

    assert spec.profile_name == "fast"
    assert spec.base_url == "https://fast.example/v1"
    assert spec.model == "qwen2.5-7b"


def test_default_profile_is_used_without_agent_binding(tmp_path):
    registry = ModelRegistry.from_yaml(write_config(tmp_path))

    assert registry.resolve(None, None).profile_name == "default"


def test_public_profiles_do_not_expose_key_environment_name(tmp_path):
    registry = ModelRegistry.from_yaml(write_config(tmp_path))

    assert "key" not in str(registry.public_profiles()).lower()


def test_factory_reads_api_key_only_when_creating_client(tmp_path, monkeypatch):
    registry = ModelRegistry.from_yaml(write_config(tmp_path))
    monkeypatch.setenv("FAST_KEY", "secret-value")

    client = ModelFactory(registry).create("fast")

    assert client.model_name == "fast-model"


def test_example_config_exposes_step_plan_text_models_without_key_metadata():
    config_path = Path(__file__).parents[1] / "config" / "models.example.yaml"
    registry = ModelRegistry.from_yaml(config_path)

    profiles = registry.public_profiles()

    assert registry.default_profile == "step-3.7-flash"
    assert {item["model"] for item in profiles} == {
        "step-3.7-flash",
        "step-router-v1",
        "step-3.5-flash-2603",
        "step-3.5-flash",
    }
    assert "key" not in str(profiles).lower()
