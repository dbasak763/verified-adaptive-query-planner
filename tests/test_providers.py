import json

import pytest

from vaqp.catalog import Catalog, Source
from vaqp.connectors.direct import DirectConnector
from vaqp.demo import prepare
from vaqp.engine import QueryEngine
from vaqp.llm_planner import LLMPlanner, ResilientPlanner
from vaqp.models import Strategy
from vaqp.providers import ChatCompletionsClient, ProviderError


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


def client_with_content(content):
    return ChatCompletionsClient(
        "https://provider.test/v1",
        "secret",
        "test-model",
        opener=lambda request, timeout: FakeResponse({"choices": [{"message": {"content": content}}]}),
    )


def test_chat_client_parses_provider_response():
    assert client_with_content("grounded answer").complete([{"role": "user", "content": "question"}]) == "grounded answer"


def test_chat_client_records_usage_latency_and_cost():
    payload = {"choices": [{"message": {"content": "answer"}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}
    client = ChatCompletionsClient(
        "https://provider.test/v1",
        "secret",
        "priced-model",
        opener=lambda request, timeout: FakeResponse(payload),
        input_cost_per_million=2.0,
        output_cost_per_million=8.0,
    )
    assert client.complete([{"role": "user", "content": "question"}]) == "answer"
    assert client.last_usage == {"input_tokens": 1000, "output_tokens": 500, "cost_usd": 0.006}
    assert client.last_latency_ms >= 0


def test_chat_client_rejects_malformed_response():
    client = ChatCompletionsClient("https://provider.test/v1", "secret", "model", opener=lambda request, timeout: FakeResponse({}))
    with pytest.raises(ProviderError):
        client.complete([{"role": "user", "content": "question"}])


def test_llm_planner_validates_structured_plan(tmp_path):
    content = json.dumps(
        {
            "steps": [
                {
                    "question": "count evaluation runs",
                    "strategy": "sql",
                    "query": "SELECT COUNT(*) FROM evaluations",
                    "confidence": 0.9,
                    "estimated_cost": 0.2,
                    "rationale": "aggregation",
                    "fallback": "full_text",
                }
            ]
        }
    )
    catalog = Catalog().register(Source("sql", Strategy.SQL, "sql")).register(Source("text", Strategy.FULL_TEXT, "text"))
    plan = LLMPlanner(client_with_content(content)).plan("count evaluation runs", catalog)
    assert plan.steps[0].strategy == Strategy.SQL
    assert plan.planner == "llm-structured-v1"


def test_resilient_planner_falls_back_on_provider_failure(tmp_path):
    broken = ChatCompletionsClient("https://provider.test/v1", "secret", "model", opener=lambda request, timeout: FakeResponse({}))
    catalog = Catalog().register(Source("direct", Strategy.DIRECT, "direct"))
    plan = ResilientPlanner(LLMPlanner(broken)).plan("What is a query planner?", catalog)
    assert plan.steps[0].strategy == Strategy.DIRECT
    assert plan.planner.endswith("llm-fallback")


def test_direct_connector_uses_provider():
    source = Source("model", Strategy.DIRECT, "model")
    answer, evidence = DirectConnector(client_with_content("provider answer")).execute("question", "question", source)
    assert answer == {"answer": "provider answer", "provider": "test-model"}
    assert evidence[0].metadata["provider"] == "test-model"


def test_llm_plan_and_direct_answer_work_end_to_end(tmp_path):
    prepare(tmp_path)
    outputs = [
        json.dumps(
            {
                "steps": [
                    {
                        "question": "What is a query planner?",
                        "strategy": "direct",
                        "query": "What is a query planner?",
                        "confidence": 0.95,
                        "estimated_cost": 0.1,
                        "rationale": "no retrieval needed",
                        "fallback": None,
                    }
                ]
            }
        ),
        "A query planner selects an execution strategy.",
    ]

    class SequenceClient:
        model = "test-model"

        def complete(self, messages, *, json_mode=False):
            return outputs.pop(0)

    client = SequenceClient()
    response = QueryEngine(
        Catalog.demo(tmp_path),
        planner=LLMPlanner(client),
        direct_client=client,
    ).query("What is a query planner?")
    assert response.verification.passed
    assert response.plan.planner == "llm-structured-v1"
    assert response.results[0].answer["provider"] == "test-model"
