import json
import os
import re
from typing import Any
from .google_gemma import (
    generate_questions_with_gemma_google,
    judge_with_gemma_google,
)
from .evaluation_metrics import compute_objective_metrics

from groq import Groq


DEFAULT_SCORING_RUBRIC: list[dict[str, Any]] = [
    {
        "key": "relevance",
        "label": "Relevance",
        "weight": 0.34,
        "description": "How well the answer addresses the question being asked.",
    },
    {
        "key": "accuracy",
        "label": "Accuracy",
        "weight": 0.33,
        "description": "Whether the technical or factual content is correct.",
    },
    {
        "key": "completeness",
        "label": "Completeness",
        "weight": 0.33,
        "description": "Whether the answer covers the full scope of the question.",
    },
]

DEFAULT_SCORING_SYSTEM_PROMPT = (
    "You evaluate interview answers using the rubric below. "
    "Score every rubric criterion on a 0-100 scale. "
    "Return strict JSON only, no markdown."
)


def _normalize_rubric(rubric: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Validate and normalise a rubric. Falls back to the default rubric if
    the supplied one has no usable rows. Weights are renormalised to sum to 1."""
    if not rubric:
        return [dict(c) for c in DEFAULT_SCORING_RUBRIC]

    cleaned: list[dict[str, Any]] = []
    used_keys: set[str] = set()
    for c in rubric:
        if not isinstance(c, dict):
            continue
        raw_label = str(c.get("label") or c.get("key") or "").strip()
        if not raw_label:
            continue
        # Build a JSON-safe snake_case key from either `key` or `label`.
        raw_key = str(c.get("key") or raw_label).strip().lower()
        key = re.sub(r"[^a-z0-9]+", "_", raw_key).strip("_") or "criterion"
        # Ensure uniqueness in case two criteria collapse to the same key.
        base = key
        idx = 2
        while key in used_keys:
            key = f"{base}_{idx}"
            idx += 1
        used_keys.add(key)
        try:
            weight = float(c.get("weight", 0))
        except (TypeError, ValueError):
            weight = 0.0
        cleaned.append({
            "key": key,
            "label": raw_label,
            "weight": max(0.0, weight),
            "description": str(c.get("description") or "").strip(),
        })

    if not cleaned:
        return [dict(c) for c in DEFAULT_SCORING_RUBRIC]

    total = sum(c["weight"] for c in cleaned)
    if total <= 0:
        # All zero weights — distribute evenly.
        even = 1.0 / len(cleaned)
        for c in cleaned:
            c["weight"] = even
    else:
        for c in cleaned:
            c["weight"] = c["weight"] / total

    return cleaned


def _extract_json_object(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def generate_candidate_questions(
    *,
    job_description: str,
    resume_text: str,
    question_count: int = 5,
    attempt_no: int | None = None,
    prior_questions: list[str] | None = None,
) -> list[dict[str, Any]]:
    groq_api_key = os.getenv("GROQ_API_KEY")
    groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set")
    client = Groq(api_key=groq_api_key)

    system_prompt = (
        "You generate interview questions tailored to a candidate resume and job description. "
        "Return strict JSON only, no markdown."
    )

    prior_block = ""
    if prior_questions:
        cleaned = [str(x).strip() for x in prior_questions if str(x).strip()]
        if cleaned:
            lines = "\n".join([f"- {p}" for p in cleaned[:20]])
            prior_block = f"""
Current attempt number:
{attempt_no or 1}

Questions already asked in previous attempts (DO NOT repeat these prompts):
{lines}
""".strip()

    user_prompt = f"""
Generate exactly {question_count} interview questions.

Constraints:
- Focus on role relevance, candidate experience, and practical depth.
- Mix question types across behavioral, technical, and screening when possible.
- Keep each prompt clear, one question per item.
- time_limit_sec should be 60-180.
- Avoid repeating questions from previous attempts; each attempt should feel fresh.

Output JSON format:
{{
  "questions": [
    {{
      "prompt": "string",
      "type": "behavioral|technical|screening|custom",
      "time_limit_sec": 120
    }}
  ]
}}

Job Description:
{job_description}

Candidate Resume:
{resume_text}

{prior_block}
""".strip()

    completion = client.chat.completions.create(
        model=groq_model,
        temperature=0.5,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = completion.choices[0].message.content or "{}"
    parsed = _extract_json_object(content)
    questions = parsed.get("questions", [])
    clean_questions: list[dict[str, Any]] = []
    for q in questions:
        prompt = str(q.get("prompt", "")).strip()
        if not prompt:
            continue
        qtype = str(q.get("type", "custom")).lower().strip() or "custom"
        time_limit = q.get("time_limit_sec")
        if isinstance(time_limit, (float, str)):
            try:
                time_limit = int(time_limit)
            except ValueError:
                time_limit = 120
        if not isinstance(time_limit, int):
            time_limit = 120
        clean_questions.append(
            {
                "prompt": prompt,
                "type": qtype,
                "time_limit_sec": max(60, min(180, time_limit)),
            }
        )
    return clean_questions[:question_count]


def score_interview_answers(
    *,
    job_description: str,
    items: list[dict[str, Any]],
    rubric: list[dict[str, Any]] | None = None,
    system_prompt: str | None = None,
    extra_instructions: str | None = None,
) -> dict[str, Any]:
    """
    Score completed interview answers. Each item: question_id, prompt, transcript.

    rubric: optional list of {key, label, weight, description}. Falls back to
            DEFAULT_SCORING_RUBRIC. Weights are renormalised to sum to 1 and the
            overall score is computed in Python from those weights — the LLM is
            only asked for per-criterion 0-100 scores so weights are actually
            applied even if the model ignores them.
    system_prompt: overrides the default judge persona / instruction line.
    extra_instructions: appended verbatim to the user prompt — useful for
            "be lenient with junior candidates", "weight technical answers
            higher", etc.

    Returns JSON with overall + per-question scores (0-100) and feedback.
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set")

    client = Groq(api_key=groq_api_key)

    norm_rubric = _normalize_rubric(rubric)
    rubric_block = "\n".join(
        f"- {c['label']} (key: {c['key']}, weight: {c['weight']:.2f})"
        + (f" — {c['description']}" if c["description"] else "")
        for c in norm_rubric
    )
    criterion_fields = ",\n      ".join(f'"{c["key"]}": <0-100>' for c in norm_rubric)

    payload_lines = []
    for it in items:
        payload_lines.append(
            f"- question_id: {it.get('question_id')}\n  prompt: {it.get('prompt', '')}\n  transcript: {it.get('transcript', '')}"
        )
    block = "\n".join(payload_lines)

    final_system_prompt = (
        (system_prompt or "").strip() or DEFAULT_SCORING_SYSTEM_PROMPT
    )

    user_prompt = f"""
Job description:
{job_description}

Scoring rubric (score every criterion 0-100):
{rubric_block}

Per-question answers:
{block}

Return JSON only — one entry in `questions` for every question_id provided:
{{
  "overall": {{
    "summary": "<2-4 sentences capturing strengths and weaknesses>"
  }},
  "questions": [
    {{
      "question_id": "<uuid string matching input>",
      {criterion_fields},
      "feedback": "<short feedback>"
    }}
  ]
}}
""".strip()

    if extra_instructions and extra_instructions.strip():
        user_prompt = f"{user_prompt}\n\nAdditional instructions:\n{extra_instructions.strip()}"

    completion = client.chat.completions.create(
        model=groq_model,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": final_system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = completion.choices[0].message.content or "{}"
    parsed = _extract_json_object(content)

    # Re-compute per-question and overall scores from the configured weights.
    # The LLM is unreliable about honouring weights — doing it in Python makes
    # the rubric weights actually mean something.
    questions_out: list[dict[str, Any]] = []
    for q in parsed.get("questions", []) or []:
        if not isinstance(q, dict):
            continue
        weighted = 0.0
        weight_sum = 0.0
        for c in norm_rubric:
            v = q.get(c["key"])
            if isinstance(v, bool):
                continue
            try:
                v_num = float(v)
            except (TypeError, ValueError):
                continue
            v_num = max(0.0, min(100.0, v_num))
            q[c["key"]] = round(v_num, 2)
            weighted += v_num * c["weight"]
            weight_sum += c["weight"]
        q["score"] = round(weighted / weight_sum) if weight_sum > 0 else None
        questions_out.append(q)

    overall = parsed.get("overall") or {}
    if not isinstance(overall, dict):
        overall = {}
    scored = [q["score"] for q in questions_out if isinstance(q.get("score"), (int, float))]
    overall["score"] = round(sum(scored) / len(scored)) if scored else None
    overall.setdefault("summary", "")

    return {
        "overall": overall,
        "questions": questions_out,
        "rubric": [
            {
                "key": c["key"],
                "label": c["label"],
                "weight": round(c["weight"], 4),
                "description": c["description"],
            }
            for c in norm_rubric
        ],
    }


def evaluate_question_models(
    *,
    job_description: str,
    resume_text: str,
    question_count: int = 5,
    models_to_test: list[str] | None = None,
    evaluator_model: str = "gemma-4-31b-it",
) -> dict[str, Any]:
    """
    Generate interview questions using multiple LLM models, then evaluate
    which model produced the best questions based on CV + job description context.
    """

    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set")

    client = Groq(api_key=groq_api_key)

    models = models_to_test or [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "qwen/qwen3-32b",
    ]

    generated_results: list[dict[str, Any]] = []

    for model in models:
        system_prompt = (
            "You generate interview questions tailored to a candidate resume "
            "and job description. Return strict JSON only."
        )

        user_prompt = f"""
Generate exactly {question_count} interview questions.

Each question should be:
- Relevant to the job description
- Based on the candidate CV/resume
- Specific, clear, and useful in an interview
- A mix of technical, behavioral, and screening questions where possible

Return JSON only:
{{
  "questions": [
    {{
      "prompt": "string",
      "type": "behavioral|technical|screening|custom",
      "time_limit_sec": 120
    }}
  ]
}}

Job Description:
{job_description}

Candidate Resume:
{resume_text}
""".strip()

        try:
            completion = client.chat.completions.create(
                model=model,
                temperature=0.5,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )

            content = completion.choices[0].message.content or "{}"
            parsed = _extract_json_object(content)
            questions = parsed.get("questions", [])

            clean_questions: list[dict[str, Any]] = []

            for q in questions:
                prompt = str(q.get("prompt", "")).strip()
                if not prompt:
                    continue

                qtype = str(q.get("type", "custom")).lower().strip()
                if qtype not in {"behavioral", "technical", "screening", "custom"}:
                    qtype = "custom"

                time_limit = q.get("time_limit_sec", 120)
                try:
                    time_limit = int(time_limit)
                except Exception:
                    time_limit = 120

                clean_questions.append(
                    {
                        "prompt": prompt,
                        "type": qtype,
                        "time_limit_sec": max(60, min(180, time_limit)),
                    }
                )

            generated_results.append(
                {
                    "model": model,
                    "questions": clean_questions[:question_count],
                    "generation_error": None,
                }
            )

        except Exception as exc:
            generated_results.append(
                {
                    "model": model,
                    "questions": [],
                    "generation_error": str(exc),
                }
            )

    try:
        gemma_result = generate_questions_with_gemma_google(
            job_description=job_description,
            resume_text=resume_text,
            question_count=question_count,
            model_id="gemma-4-31b-it",
        )

        generated_results.append(gemma_result)

    except Exception as exc:
        generated_results.append({
            "model": "gemma-4-31b-it",
            "provider": "google_ai_studio",
            "questions": [],
            "generation_error": str(exc),
        })


    evaluator_system_prompt = (
        "You are an expert evaluator for AI-generated interview questions. "
        "Evaluate each model fairly using the provided rubric. "
        "Return strict JSON only, no markdown."
    )

    # Strip the questions back out of what we send the evaluator — it doesn't
    # need to echo them, and including them in its response was blowing the
    # token budget and truncating the results list.
    evaluator_payload = [
        {
            "model": r["model"],
            "questions": r.get("questions", []),
            "generation_error": r.get("generation_error"),
        }
        for r in generated_results
    ]
    model_names = [r["model"] for r in generated_results]

    evaluator_user_prompt = f"""
Evaluate the generated interview questions from each model.

Score EVERY model in the list below, even if it produced no questions
(generation_error not null) — give it zeros and explain in weaknesses.
You MUST return one result entry per model, in the same order.

Models to score (in order): {json.dumps(model_names)}

Scoring criteria (0-100 each):
- cv_relevance: how well questions use the candidate CV/resume
- job_relevance: how well questions match the job description
- specificity: how specific and non-generic the questions are
- diversity: variety of question types and topics
- clarity: how clear and interview-ready the questions are

Return JSON only (do NOT include the questions array — we already have it):
{{
  "results": [
    {{
      "model": "model name",
      "cv_relevance": 0,
      "job_relevance": 0,
      "specificity": 0,
      "diversity": 0,
      "clarity": 0,
      "strengths": "short explanation",
      "weaknesses": "short explanation"
    }}
  ]
}}

Job Description:
{job_description}

Candidate Resume:
{resume_text}

Generated Questions:
{json.dumps(evaluator_payload, indent=2)}
""".strip()

    try:
        evaluation = judge_with_gemma_google(
            system_prompt=evaluator_system_prompt,
            user_prompt=evaluator_user_prompt,
            model_id=evaluator_model,
        )
    except Exception:
        evaluation = {}

    scored_by_model = {
        r.get("model"): r
        for r in evaluation.get("results", [])
        if isinstance(r, dict) and r.get("model")
    }

    # Backfill any model the evaluator skipped (truncation, refusal, etc.) so
    # every generated model appears in the final results.
    results: list[dict[str, Any]] = []
    for gen in generated_results:
        model_name = gen["model"]
        scored = scored_by_model.get(model_name)
        gen_error = gen.get("generation_error")

        if scored is None:
            scored = {
                "model": model_name,
                "cv_relevance": 0,
                "job_relevance": 0,
                "specificity": 0,
                "diversity": 0,
                "clarity": 0,
                "strengths": "",
                "weaknesses": (
                    f"Generation failed: {gen_error}"
                    if gen_error
                    else "Evaluator did not return a score for this model."
                ),
            }

        scored["questions"] = gen.get("questions", [])

        try:
            scored["llm_judge_score"] = round(
                scored.get("cv_relevance", 0) * 0.30
                + scored.get("job_relevance", 0) * 0.25
                + scored.get("specificity", 0) * 0.20
                + scored.get("diversity", 0) * 0.15
                + scored.get("clarity", 0) * 0.10,
                2,
            )
        except Exception:
            scored["llm_judge_score"] = 0

        # Objective embedding-based metrics (independent of the LLM judge).
        scored["objective_metrics"] = compute_objective_metrics(
            scored["questions"], job_description, resume_text
        )

        # Final score = 60% LLM judge + 40% objective metrics. The blend
        # reduces same-family bias in the judge and rewards models that score
        # well on reproducible, deterministic signals.
        scored["overall_score"] = round(
            0.6 * scored["llm_judge_score"]
            + 0.4 * scored["objective_metrics"]["composite_objective_score"],
            2,
        )

        results.append(scored)

    results = sorted(results, key=lambda x: x.get("overall_score", 0), reverse=True)

    return {
        "best_model": results[0]["model"] if results else None,
        "results": results,
        "raw_generations": generated_results,
        "evaluation_method": {
            "llm_judge": evaluator_model,
            "judge_weight": 0.6,
            "objective_weight": 0.4,
            "objective_metrics": [
                "context_relevance (cosine sim vs JD+resume)",
                "diversity (1 - mean intra-question cosine sim)",
                "type_coverage (behavioral/technical/screening/custom)",
                "duplicate_count (cosine > 0.9 pairs)",
            ],
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        },
    }


def _score_with_single_model(
    *,
    job_description: str,
    items: list[dict[str, Any]],
    norm_rubric: list[dict[str, Any]],
    model: str,
    provider: str,
) -> dict[str, Any]:
    rubric_block = "\n".join(
        f"- {c['label']} (key: {c['key']}, weight: {c['weight']:.2f})"
        + (f" — {c['description']}" if c["description"] else "")
        for c in norm_rubric
    )
    criterion_fields = ",\n      ".join(f'"{c["key"]}": <0-100>' for c in norm_rubric)

    block = "\n".join(
        f"- question_id: {it.get('question_id')}\n  prompt: {it.get('prompt', '')}\n  transcript: {it.get('transcript', '')}"
        for it in items
    )

    user_prompt = f"""
Job description:
{job_description}

Scoring rubric (score every criterion 0-100):
{rubric_block}

Per-question answers:
{block}

Return JSON only — one entry in `questions` for every question_id provided:
{{
  "overall": {{
    "summary": "<2-4 sentences capturing strengths and weaknesses>"
  }},
  "questions": [
    {{
      "question_id": "<uuid string matching input>",
      {criterion_fields},
      "feedback": "<short feedback>"
    }}
  ]
}}
""".strip()

    if provider == "google_ai_studio":
        parsed = judge_with_gemma_google(
            system_prompt=DEFAULT_SCORING_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model_id=model,
        )
    else:
        groq_api_key = os.getenv("GROQ_API_KEY")
        if not groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not set")
        client = Groq(api_key=groq_api_key)
        completion = client.chat.completions.create(
            model=model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": DEFAULT_SCORING_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        parsed = _extract_json_object(completion.choices[0].message.content or "{}")

    questions_out: list[dict[str, Any]] = []
    for q in parsed.get("questions", []) or []:
        if not isinstance(q, dict):
            continue
        weighted = 0.0
        weight_sum = 0.0
        for c in norm_rubric:
            v = q.get(c["key"])
            if isinstance(v, bool):
                continue
            try:
                v_num = float(v)
            except (TypeError, ValueError):
                continue
            v_num = max(0.0, min(100.0, v_num))
            q[c["key"]] = round(v_num, 2)
            weighted += v_num * c["weight"]
            weight_sum += c["weight"]
        q["score"] = round(weighted / weight_sum) if weight_sum > 0 else None
        questions_out.append(q)

    overall = parsed.get("overall") or {}
    if not isinstance(overall, dict):
        overall = {}
    scored = [q["score"] for q in questions_out if isinstance(q.get("score"), (int, float))]
    overall["score"] = round(sum(scored) / len(scored)) if scored else None
    overall.setdefault("summary", "")

    return {"overall": overall, "questions": questions_out}


def evaluate_scoring_models(
    *,
    job_description: str,
    items: list[dict[str, Any]],
    rubric: list[dict[str, Any]] | None = None,
    evaluator_model: str = "gemma-4-31b-it",
) -> dict[str, Any]:
    """
    Score interview answers using all 6 models, then meta-evaluate which model
    produced the most reliable, consistent, and high-quality scores.

    Evaluator: Gemma 4 31B IT via Google AI Studio (strongest available judge).
    Scoring criteria weights:
      score_consistency 0.25 | feedback_quality 0.25 | criterion_discrimination 0.20
      justification_accuracy 0.15 | overall_reliability 0.15
    """
    models_to_test = [
        {"model": "openai/gpt-oss-20b", "provider": "groq"},
        {"model": "openai/gpt-oss-120b", "provider": "groq"},
        {"model": "llama-3.3-70b-versatile", "provider": "groq"},
        {"model": "llama-3.1-8b-instant", "provider": "groq"},
        {"model": "qwen/qwen3-32b", "provider": "groq"},
        {"model": "gemma-4-31b-it", "provider": "google_ai_studio"},
    ]

    norm_rubric = _normalize_rubric(rubric)
    scoring_results: list[dict[str, Any]] = []

    for m in models_to_test:
        try:
            output = _score_with_single_model(
                job_description=job_description,
                items=items,
                norm_rubric=norm_rubric,
                model=m["model"],
                provider=m["provider"],
            )
            scoring_results.append({
                "model": m["model"],
                "provider": m["provider"],
                "scoring_output": output,
                "scoring_error": None,
            })
        except Exception as exc:
            scoring_results.append({
                "model": m["model"],
                "provider": m["provider"],
                "scoring_output": {},
                "scoring_error": str(exc),
            })

    model_names = [r["model"] for r in scoring_results]
    evaluator_payload = [
        {
            "model": r["model"],
            "scoring_output": r["scoring_output"],
            "scoring_error": r["scoring_error"],
        }
        for r in scoring_results
    ]

    evaluator_system_prompt = (
        "You are an expert meta-evaluator assessing the quality of AI scoring systems "
        "for interview answers. Evaluate each model's scoring output for consistency, "
        "feedback quality, and reliability. Return strict JSON only, no markdown."
    )

    evaluator_user_prompt = f"""
Evaluate the scoring output from each model below.

Score EVERY model in the list. If a model has a scoring_error, give it zeros and explain in weaknesses.
You MUST return one result entry per model, in the same order.

Models to score (in order): {json.dumps(model_names)}

Evaluation criteria (0-100 each):
- score_consistency: Are scores internally consistent across questions and criteria? Do similar-quality answers get similar scores?
- feedback_quality: Is the per-question feedback specific, actionable, and aligned with the score given?
- criterion_discrimination: Does the model differentiate meaningfully between criteria (not just give identical scores for all)?
- justification_accuracy: Does the overall summary accurately reflect the per-question scores and actual answer quality?
- overall_reliability: Would you trust this model's scores in a real hiring context?

Return JSON only:
{{
  "results": [
    {{
      "model": "model name",
      "score_consistency": 0,
      "feedback_quality": 0,
      "criterion_discrimination": 0,
      "justification_accuracy": 0,
      "overall_reliability": 0,
      "strengths": "short explanation",
      "weaknesses": "short explanation"
    }}
  ]
}}

Job Description:
{job_description}

Scoring Outputs Per Model:
{json.dumps(evaluator_payload, indent=2)}
""".strip()

    try:
        evaluation = judge_with_gemma_google(
            system_prompt=evaluator_system_prompt,
            user_prompt=evaluator_user_prompt,
            model_id=evaluator_model,
        )
    except Exception:
        evaluation = {}

    scored_by_model = {
        r.get("model"): r
        for r in evaluation.get("results", [])
        if isinstance(r, dict) and r.get("model")
    }

    results: list[dict[str, Any]] = []
    for sr in scoring_results:
        model_name = sr["model"]
        judged = scored_by_model.get(model_name)
        scoring_error = sr.get("scoring_error")

        if judged is None:
            judged = {
                "model": model_name,
                "score_consistency": 0,
                "feedback_quality": 0,
                "criterion_discrimination": 0,
                "justification_accuracy": 0,
                "overall_reliability": 0,
                "strengths": "",
                "weaknesses": (
                    f"Scoring failed: {scoring_error}"
                    if scoring_error
                    else "Evaluator did not return a score for this model."
                ),
            }

        judged["provider"] = sr["provider"]
        judged["scoring_output"] = sr.get("scoring_output", {})
        judged["scoring_error"] = scoring_error

        try:
            judged["llm_judge_score"] = round(
                judged.get("score_consistency", 0) * 0.25
                + judged.get("feedback_quality", 0) * 0.25
                + judged.get("criterion_discrimination", 0) * 0.20
                + judged.get("justification_accuracy", 0) * 0.15
                + judged.get("overall_reliability", 0) * 0.15,
                2,
            )
        except Exception:
            judged["llm_judge_score"] = 0.0

        results.append(judged)

    results = sorted(results, key=lambda x: x.get("llm_judge_score", 0), reverse=True)

    return {
        "best_model": results[0]["model"] if results else None,
        "results": results,
        "evaluation_method": {
            "llm_judge": evaluator_model,
            "judge_provider": "google_ai_studio",
            "criteria_weights": {
                "score_consistency": 0.25,
                "feedback_quality": 0.25,
                "criterion_discrimination": 0.20,
                "justification_accuracy": 0.15,
                "overall_reliability": 0.15,
            },
        },
    }