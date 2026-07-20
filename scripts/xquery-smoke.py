from __future__ import annotations

import argparse
from pathlib import Path

from vaqp.catalog import Source
from vaqp.connectors.xquery_jar import XQueryJarConnector
from vaqp.models import Strategy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--processor-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.processor_root.resolve()
    source = Source(
        "legacy-xquery",
        Strategy.HIERARCHICAL,
        "Original XQuery processor",
        {"jar": str(root / "build" / "xquery-processor.jar"), "path": str(root / "examples" / "library.xml")},
    )
    query = (root / "examples" / "query.xq").read_text()
    answer, evidence = XQueryJarConnector().execute(query, "Find Ada's books", source)
    assert "Foundations of XML" in answer
    assert evidence[0].metadata["engine"] == "xquery-processor.jar"
    print("XQuery adapter verified against the original processor JAR")


if __name__ == "__main__":
    main()
