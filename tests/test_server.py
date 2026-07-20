import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from vaqp.catalog import Catalog
from vaqp.demo import prepare
from vaqp.engine import QueryEngine
from vaqp.server import build_server


@pytest.fixture
def api(tmp_path):
    prepare(tmp_path)
    server = build_server("127.0.0.1", 0, QueryEngine(Catalog.demo(tmp_path)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def read_json(url):
    with urlopen(url, timeout=2) as response:
        return response.status, json.loads(response.read())


def test_health_readiness_and_capabilities(api):
    assert read_json(f"{api}/healthz") == (200, {"status": "ok"})
    ready_status, ready = read_json(f"{api}/readyz")
    assert ready_status == 200
    assert ready["status"] == "ready"
    _, capabilities = read_json(f"{api}/capabilities")
    assert set(capabilities["strategies"]) == {"sql", "graph", "vector", "full_text", "hierarchical", "direct"}


def test_query_endpoint_returns_verified_trace(api):
    request = Request(
        f"{api}/query",
        data=json.dumps({"question": "What is the average faithfulness score by model family?"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=2) as response:
        body = json.loads(response.read())
    assert body["verification"]["passed"] is True
    assert body["plan"]["steps"][0]["strategy"] == "sql"


def test_query_endpoint_rejects_bad_shape(api):
    request = Request(
        f"{api}/query",
        data=json.dumps({"question": 42}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(HTTPError) as error:
        urlopen(request, timeout=2)
    assert error.value.code == 400
