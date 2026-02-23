from pathlib import Path


def test_project_structure() -> None:
    required_dirs = [
        "src",
        "tests",
        "config",
        "src/data_processing",
        "src/database",
        "src/rag",
        "src/validation",
        "src/models",
        "src/api",
    ]
    for dir_name in required_dirs:
        assert Path(dir_name).exists(), f"Missing directory: {dir_name}"


def test_requirements_file() -> None:
    req_file = Path("requirements.txt")
    assert req_file.exists()
    content = req_file.read_text(encoding="utf-8")
    assert "langchain" in content
    assert "chromadb" in content
    assert "fastapi" in content


def test_env_example() -> None:
    assert Path(".env.example").exists()
