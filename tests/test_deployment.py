from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_container_uses_writable_runtime_data_mount():
    dockerfile = (ROOT / "Dockerfile").read_text()
    compose = (ROOT / "compose.yaml").read_text()
    assert '"--data-dir", "/data"' in dockerfile
    assert "/data:mode=1777" in compose
    assert "read_only: true" in compose


def test_production_compose_defines_database_dependencies():
    compose = (ROOT / "compose.production.yaml").read_text()
    assert "postgres:" in compose
    assert "neo4j:" in compose
    assert '"production"' in compose


def test_packaged_demo_assets_are_declared():
    project = (ROOT / "pyproject.toml").read_text()
    assert 'vaqp = ["data/*.json", "data/*.xml"]' in project
