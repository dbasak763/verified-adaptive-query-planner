from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from time import perf_counter

from vaqp.models import Strategy
from vaqp.providers import ChatCompletionsClient

LABELS = tuple(strategy.value for strategy in Strategy)
FEW_SHOT = [
    ("Calculate average faithfulness by model family", "sql"),
    ("Trace the lineage from dataset-support-v2", "graph"),
    ("Find semantically related guidance for grounding recovery", "vector"),
    ("Locate the exact code EVAL-217", "full_text"),
    ("Which registry artifacts target python311", "hierarchical"),
    ("Define confidence calibration", "direct"),
]


def instructions() -> str:
    return (
        "Route the final question to exactly one heterogeneous-data strategy.\n"
        "sql = aggregate or filter structured evaluation rows\n"
        "graph = traverse model, dataset, pipeline, or report lineage\n"
        "vector = semantic or meaning-based document retrieval\n"
        "full_text = literal phrase, identifier, or exact-code lookup\n"
        "hierarchical = query nested XML/JSON artifact metadata\n"
        "direct = answer from general knowledge without project data\n"
        f"Allowed labels: {', '.join(LABELS)}. Respond with one allowed label only, without explanation."
    )


def messages(question: str) -> list[dict[str, str]]:
    output = [{"role": "system", "content": instructions()}]
    for example, label in FEW_SHOT:
        output.extend([{"role": "user", "content": example}, {"role": "assistant", "content": label}])
    output.append({"role": "user", "content": question})
    return output


def parse_label(text: str) -> Strategy | None:
    normalized = text.strip().lower().replace("-", "_")
    matches = re.findall(r"(?:full_text|hierarchical|vector|graph|direct|sql)", normalized)
    if not matches:
        return None
    return Strategy(matches[0])


def provider_predictions(records: list[dict]) -> tuple[list[dict], dict]:
    client = ChatCompletionsClient.from_env()
    predictions = []
    for record in records:
        request_messages = messages(record["question"])
        request_messages[-1]["content"] += '\nReturn JSON: {"strategy":"label","confidence":0.0}'
        content = client.complete(request_messages, json_mode=True)
        parsed = json.loads(content)
        strategy = Strategy(parsed["strategy"])
        confidence = min(max(float(parsed["confidence"]), 1 / len(LABELS)), 1.0)
        predictions.append(
            {
                "id": record["id"],
                "predicted_strategy": strategy.value,
                "parse_valid": True,
                "confidence": confidence,
                "latency_ms": client.last_latency_ms,
                "input_tokens": client.last_usage.get("input_tokens", 0),
                "output_tokens": client.last_usage.get("output_tokens", 0),
                "cost_usd": client.last_cost_usd,
            }
        )
    return predictions, {"backend": "chat_completions", "model": client.model, "base_url": client.base_url}


def transformers_predictions(records: list[dict], model_name: str, batch_size: int) -> tuple[list[dict], dict]:
    try:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise SystemExit("install torch and transformers to use --backend transformers") from exc
    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device in {"mps", "cuda"} else torch.float32
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(model_name, dtype=dtype).to(device)
    model.eval()
    model.generation_config.temperature = None
    model.generation_config.top_p = None
    model.generation_config.top_k = None
    predictions = []
    for offset in range(0, len(records), batch_size):
        batch = records[offset : offset + batch_size]
        conversations = [messages(record["question"]) for record in batch]
        prompts = [tokenizer.apply_chat_template(conversation, tokenize=False, add_generation_prompt=True) for conversation in conversations]
        encoded = tokenizer(prompts, return_tensors="pt", padding=True).to(device)
        started = perf_counter()
        with torch.inference_mode():
            generated = model.generate(
                **encoded,
                max_new_tokens=5,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
                return_dict_in_generate=True,
                output_scores=True,
            )
        elapsed_ms = (perf_counter() - started) * 1000
        new_tokens = generated.sequences[:, encoded.input_ids.shape[1] :]
        decoded = tokenizer.batch_decode(new_tokens, skip_special_tokens=True)
        for row_index, (record, text) in enumerate(zip(batch, decoded, strict=True)):
            parsed_strategy = parse_label(text)
            strategy = parsed_strategy or Strategy.DIRECT
            token_probabilities = []
            for token_index, scores in enumerate(generated.scores):
                token_id = int(new_tokens[row_index, token_index])
                if token_id == tokenizer.pad_token_id:
                    continue
                token_probabilities.append(float(torch.softmax(scores[row_index].float(), dim=-1)[token_id].cpu()))
            confidence = math.exp(sum(math.log(max(value, 1e-12)) for value in token_probabilities) / len(token_probabilities)) if token_probabilities else 1 / len(LABELS)
            predictions.append(
                {
                    "id": record["id"],
                    "predicted_strategy": strategy.value,
                    "raw_output": text.strip(),
                    "parse_valid": parsed_strategy is not None,
                    "confidence": min(max(confidence, 1 / len(LABELS)), 1.0) if parsed_strategy else 1 / len(LABELS),
                    "latency_ms": elapsed_ms / len(batch),
                    "input_tokens": int(encoded.attention_mask[row_index].sum().cpu()),
                    "output_tokens": len(token_probabilities),
                    "cost_usd": 0.0,
                }
            )
    metadata = {
        "backend": "transformers_local",
        "model": model_name,
        "device": device,
        "dtype": str(dtype),
        "transformers_version": transformers.__version__,
        "torch_version": torch.__version__,
        "platform": platform.platform(),
        "marginal_api_cost_usd": 0.0,
        "invalid_outputs": sum(not row["parse_valid"] for row in predictions),
    }
    return predictions, metadata


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Run a real prompted language-model router on the frozen held-out split")
    parser.add_argument("--backend", choices=("provider", "transformers"), default="provider")
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--data", type=Path, default=root / "evaluation" / "research_data" / "test.jsonl")
    parser.add_argument("--output", type=Path, default=root / "evaluation" / "results" / "llm_predictions.json")
    parser.add_argument("--limit", type=int, help="development-only limit; omit for a comparable full-split artifact")
    args = parser.parse_args()
    records = [json.loads(line) for line in args.data.read_text().splitlines() if line]
    if args.limit:
        records = records[: args.limit]
    if args.backend == "provider":
        predictions, metadata = provider_predictions(records)
    else:
        predictions, metadata = transformers_predictions(records, args.model, args.batch_size)
    metadata |= {
        "created_at": datetime.now(UTC).isoformat(),
        "records": len(records),
        "dataset_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "prompt_sha256": hashlib.sha256(json.dumps(messages("{question}"), sort_keys=True).encode()).hexdigest(),
        "few_shot_examples": len(FEW_SHOT),
        "temperature": 0,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"metadata": metadata, "predictions": predictions}, indent=2, sort_keys=True) + "\n")
    expected = {record["id"]: Strategy(record["expected_strategy"]) for record in records}
    accuracy = mean(row.get("parse_valid", True) and Strategy(row["predicted_strategy"]) == expected[row["id"]] for row in predictions)
    print(json.dumps({"output": str(args.output), "accuracy": accuracy, **metadata}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
