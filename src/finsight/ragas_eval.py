"""Optional paid LLM-judge evaluation; no synthetic substitute for a missing score."""

import math
import os

from finsight.config import get_settings


async def evaluate_faithfulness(samples: list[dict]) -> dict:
    settings = get_settings()
    model = settings.eval_model or settings.llm_model
    if not settings.openai_api_key.get_secret_value() or not model:
        return {
            "status": "not_run",
            "reason": "Missing OPENAI_API_KEY or evaluator model",
            "scores": [],
        }
    os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
    try:
        from openai import AsyncOpenAI
        from ragas.llms import llm_factory
        from ragas.metrics.collections import Faithfulness
    except ImportError:
        return {"status": "not_run", "reason": "Install the eval extra", "scores": []}
    scores = []
    try:
        async with AsyncOpenAI(
            api_key=settings.openai_api_key.get_secret_value(), timeout=30, max_retries=0
        ) as client:
            scorer = Faithfulness(llm=llm_factory(model, client=client))
            for sample in samples:
                result = await scorer.ascore(
                    user_input=sample["question"],
                    response=sample["answer"],
                    retrieved_contexts=sample["contexts"],
                )
                value = float(result.value)
                if not math.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError("Invalid judge score")
                scores.append({"case": sample["id"], "faithfulness": value})
    except Exception as exc:
        return {
            "status": "failed",
            "error_type": type(exc).__name__,
            "model": model,
            "scores": scores,
        }
    return {
        "status": "completed",
        "model": model,
        "scores": scores,
        "limitation": (
            "LLM-judge estimates on development questions; not independent factual verification."
        ),
    }
