from __future__ import annotations

import argparse
import json
from pathlib import Path

from .catalog import Catalog
from .demo import default_root, prepare
from .engine import QueryEngine
from .learned_router import LearnedRouter
from .llm_planner import LLMPlanner, ResilientPlanner
from .providers import ChatCompletionsClient
from .server import serve


def main() -> None:
    parser = argparse.ArgumentParser(prog="vaqp", description="Verified adaptive query planner")
    parser.add_argument("--data-dir", type=Path, default=default_root())
    parser.add_argument("--planner", choices=("heuristic", "learned", "llm"), default="learned")
    parser.add_argument("--router-model", type=Path, help="override the packaged learned-router model")
    parser.add_argument("--profile", choices=("demo", "production"), default="demo")
    subparsers = parser.add_subparsers(dest="command", required=True)
    query_parser = subparsers.add_parser("query")
    query_parser.add_argument("question")
    serve_parser = subparsers.add_parser("serve")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    prepare(args.data_dir)
    client = ChatCompletionsClient.from_env() if args.planner == "llm" else None
    if args.planner == "llm":
        planner = ResilientPlanner(LLMPlanner(client))
    elif args.planner == "learned":
        planner = LearnedRouter.from_path(args.router_model) if args.router_model else LearnedRouter.packaged()
    else:
        planner = None
    catalog = Catalog.production(args.data_dir) if args.profile == "production" else Catalog.demo(args.data_dir)
    if args.command == "serve":
        serve(args.host, args.port, catalog, planner=planner, direct_client=client)
        return
    response = QueryEngine(catalog, planner=planner, direct_client=client).query(args.question)
    print(json.dumps(response.to_dict(), indent=2, default=str))


if __name__ == "__main__":
    main()
