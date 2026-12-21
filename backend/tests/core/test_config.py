from pathlib import Path

from artwall.core.config import Settings


def test_from_env_loads_missing_values_from_dotenv_without_overriding_environment(
    tmp_path: Path, monkeypatch
) -> None:
    dotenv_root = tmp_path / "dotenv-art"
    dotenv_data = tmp_path / "dotenv-data"
    shell_root = tmp_path / "shell-art"
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"ART_ROOT={dotenv_root}\nDATA_DIR={dotenv_data}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ART_ROOT", str(shell_root))
    monkeypatch.delenv("DATA_DIR", raising=False)

    settings = Settings.from_env(env_file=env_file)

    assert settings.art_root == shell_root.resolve()
    assert settings.data_dir == dotenv_data.resolve()


def test_from_env_loads_the_curator_connection(
    tmp_path: Path, monkeypatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "CURATOR_MODEL_ADDRESS=https://models.example.com/v1\n"
        "CURATOR_MODEL_NAME=qwen3-vl-8b\n"
        "CURATOR_MODEL_API_KEY=sk-from-dotenv\n",
        encoding="utf-8",
    )
    for name in (
        "CURATOR_MODEL_ADDRESS",
        "CURATOR_MODEL_NAME",
        "CURATOR_MODEL_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings.from_env(env_file=env_file)

    assert settings.curator_address == "https://models.example.com/v1"
    assert settings.curator_model == "qwen3-vl-8b"
    assert settings.curator_key == "sk-from-dotenv"


def test_from_env_treats_empty_dotenv_values_as_unset(
    tmp_path: Path, monkeypatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ART_ROOT=\nDATA_DIR=\nCURATOR_MODEL_ADDRESS=\n"
        "CURATOR_MODEL_NAME=\nCURATOR_MODEL_API_KEY=\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("ART_ROOT", raising=False)
    monkeypatch.delenv("DATA_DIR", raising=False)
    for name in (
        "CURATOR_MODEL_ADDRESS",
        "CURATOR_MODEL_NAME",
        "CURATOR_MODEL_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings.from_env(env_file=env_file)

    assert settings.art_root == Path("art").resolve()
    assert settings.data_dir == Path("~/.artwall").expanduser().resolve()
    assert settings.curator_address == ""
    assert settings.curator_model == ""
    assert settings.curator_key is None
