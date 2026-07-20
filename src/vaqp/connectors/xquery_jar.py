from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from ..catalog import Source
from ..models import Evidence


class XQueryJarConnector:
    """Adapter for the JAR produced by dbasak763/xquery-processor."""

    def execute(self, query: str, question: str, source: Source) -> tuple[object, list[Evidence]]:
        if len(query) > 20_000:
            raise ValueError("XQuery exceeds 20000 characters")
        if shutil.which("java") is None:
            raise RuntimeError("Java runtime is not available")
        jar = Path(source.config["jar"]).resolve()
        xml = Path(source.config["path"]).resolve()
        if not jar.is_file() or not xml.is_file():
            raise FileNotFoundError("configured XQuery JAR or XML source does not exist")
        with tempfile.TemporaryDirectory(prefix="vaqp-xquery-") as temp:
            temp_path = Path(temp)
            query_file = temp_path / "query.xq"
            output_file = temp_path / "result.xml"
            query_file.write_text(query)
            completed = subprocess.run(
                ["java", "-jar", str(jar), str(xml), str(query_file), str(output_file)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if completed.returncode:
                raise RuntimeError(completed.stderr.strip() or "XQuery execution failed")
            if not output_file.exists():
                raise RuntimeError("XQuery engine did not produce an output file")
            content = output_file.read_text()
            if len(content) > 5_000_000:
                raise RuntimeError("XQuery result exceeds 5 MB")
        evidence = [Evidence(source=source.name, locator=f"xquery:{query}", content=content, metadata={"engine": "xquery-processor.jar"})]
        return content, evidence
