import json

from vaqp.demo import ASSET_NAMES, prepare


def test_prepare_materializes_every_demo_asset(tmp_path):
    prepare(tmp_path)
    assert (tmp_path / "demo.db").is_file()
    assert all((tmp_path / name).is_file() for name in ASSET_NAMES)


def test_prepare_does_not_overwrite_user_data_without_reset(tmp_path):
    prepare(tmp_path)
    custom = [{"id": "custom", "title": "Custom", "body": "Preserved"}]
    (tmp_path / "documents.json").write_text(json.dumps(custom))
    prepare(tmp_path)
    assert json.loads((tmp_path / "documents.json").read_text()) == custom


def test_prepare_reset_restores_seed_data(tmp_path):
    prepare(tmp_path)
    (tmp_path / "documents.json").write_text("[]")
    prepare(tmp_path, reset=True)
    assert json.loads((tmp_path / "documents.json").read_text())
