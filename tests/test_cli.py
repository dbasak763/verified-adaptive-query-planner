import json
import sys

from vaqp.cli import main


def test_cli_query_returns_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["vaqp", "--data-dir", str(tmp_path), "query", "What is the average faithfulness score by model family?"],
    )
    main()
    body = json.loads(capsys.readouterr().out)
    assert body["verification"]["passed"] is True
    assert body["plan"]["steps"][0]["strategy"] == "sql"
    assert body["plan"]["planner"] == "learned-hash-softmax-v1"
