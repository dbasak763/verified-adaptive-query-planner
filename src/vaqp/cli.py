from __future__ import annotations

import argparse
import json
from pathlib import Path

from .catalog import Catalog
from .demo import default_root, initialize
from .engine import QueryEngine
from .llm_planner import LLMPlanner, ResilientPlanner
from .server import serve


def main() -> None:
    parser = argparse.ArgumentParser(prog="vaqp", description="Verified adaptive query planner")
    parser.add_argument("--data-dir", type=Path, default=default_root())
    parser.add_argument("--planner", choices=("heuristic", "llm"), default="heuristic")
    subparsers = parser.add_subparsers(dest="command", required=True)
    query_parser = subparsers.add_parser("query")
    query_parser.add_argument("question")
    serve_parser = subparsers.add_parser("serve")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    initialize(args.data_dir)
    if args.command == "serve":
        serve(args.host, args.port, args.data_dir)
        return
    planner = ResilientPlanner(LLMPlanner.from_env()) if args.planner == "llm" else None
    response = QueryEngine(Catalog.demo(args.data_dir), planner=planner).query(args.question)
    print(json.dumps(response.to_dict(), indent=2, default=str))


if __name__ == "__main__":
    main()
