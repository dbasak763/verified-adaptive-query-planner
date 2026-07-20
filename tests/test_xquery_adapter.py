from types import SimpleNamespace

import pytest

from vaqp.catalog import Source
from vaqp.connectors.xquery_jar import XQueryJarConnector
from vaqp.models import Strategy


def test_xquery_adapter_invokes_jar_without_shell(tmp_path, monkeypatch):
    jar = tmp_path / "engine.jar"
    xml = tmp_path / "input.xml"
    jar.write_bytes(b"jar")
    xml.write_text("<root><item>ok</item></root>")
    source = Source("xml", Strategy.HIERARCHICAL, "xml", {"jar": str(jar), "path": str(xml)})
    monkeypatch.setattr("vaqp.connectors.xquery_jar.shutil.which", lambda name: "/usr/bin/java")

    def fake_run(arguments, **kwargs):
        assert arguments[:3] == ["java", "-jar", str(jar)]
        assert kwargs["timeout"] == 15
        assert "shell" not in kwargs
        output = arguments[-1]
        from pathlib import Path

        Path(output).write_text("<RESULT><item>ok</item></RESULT>")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr("vaqp.connectors.xquery_jar.subprocess.run", fake_run)
    answer, evidence = XQueryJarConnector().execute("//item", "items", source)
    assert "<item>ok</item>" in answer
    assert evidence[0].metadata["engine"] == "xquery-processor.jar"


def test_xquery_adapter_reports_missing_java(tmp_path, monkeypatch):
    monkeypatch.setattr("vaqp.connectors.xquery_jar.shutil.which", lambda name: None)
    source = Source("xml", Strategy.HIERARCHICAL, "xml", {"jar": str(tmp_path / "missing.jar"), "path": str(tmp_path / "missing.xml")})
    with pytest.raises(RuntimeError, match="Java runtime"):
        XQueryJarConnector().execute("//item", "items", source)
