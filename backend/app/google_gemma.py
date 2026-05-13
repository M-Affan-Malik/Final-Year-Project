import json
import os
import re

from openai import OpenAI


# Google AI Studio exposes Gemma + Gemini through an OpenAI-compatible endpoint.
# Get a key at https://aistudio.google.com/app/apikey
_GOOGLE_AI_API_KEY = (
    os.getenv("GOOGLE_AI_STUDIO_API_KEY")
    or os.getenv("GOOGLE_API_KEY")
    or os.getenv("GEMINI_API_KEY")
)
_GOOGLE_AI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


def _strip_reasoning_tags(text: str) -> str:
    # Gemma 4 emits internal reasoning inside <thought>...</thought> (and
    # related variants). The reasoning block typically contains stray `{...}`
    # literals (e.g. the JSON format spec the model is echoing back), which
    # poisons greedy `\{.*\}` extraction. Strip these blocks before parsing.
    return re.sub(
        r"<\s*(thought|thinking|reasoning|analysis|scratchpad)\s*>.*?<\s*/\s*\1\s*>",
        "",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )


def _strip_code_fences(text: str) -> str:
    # Gemma frequently wraps JSON in ```json ... ``` or ``` ... ```
    text = _strip_reasoning_tags(text).strip()
    fence = re.match(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", text, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    return text


def _loosen_json(text: str) -> str:
    # Drop trailing commas before } or ] — the most common Gemma slip.
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    # Replace smart/curly quotes with straight quotes.
    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("‘", "'").replace("’", "'")
    return text


def _close_truncated(text: str) -> str:
    # If Gemma got cut off mid-output, balance braces/brackets so the
    # fragment up to the cutoff still parses.
    opens_curly = text.count("{") - text.count("}")
    opens_square = text.count("[") - text.count("]")
    if opens_curly < 0 or opens_square < 0:
        return text
    # Trim a trailing comma or partial token before closing.
    trimmed = re.sub(r"[,\s]*$", "", text)
    return trimmed + ("]" * opens_square) + ("}" * opens_curly)


def _try_loads(text: str):
    try:
        return json.loads(text)
    except Exception:
        return None


def _extract_json(text: str):
    text = _strip_code_fences(text)

    parsed = _try_loads(text)
    if parsed is not None:
        return parsed

    parsed = _try_loads(_loosen_json(text))
    if parsed is not None:
        return parsed

    obj_match = re.search(r"\{.*\}", text, re.DOTALL)
    if obj_match:
        candidate = obj_match.group(0)
        for variant in (candidate, _loosen_json(candidate)):
            parsed = _try_loads(variant)
            if parsed is not None:
                return parsed

    list_match = re.search(r"\[.*\]", text, re.DOTALL)
    if list_match:
        candidate = list_match.group(0)
        for variant in (candidate, _loosen_json(candidate)):
            parsed = _try_loads(variant)
            if parsed is not None:
                return parsed

    # Last-ditch: assume Gemma was truncated mid-array. Take from the first
    # opening brace and try to balance whatever's open.
    first_brace = text.find("{")
    if first_brace != -1:
        fragment = text[first_brace:]
        for variant in (
            _close_truncated(fragment),
            _close_truncated(_loosen_json(fragment)),
        ):
            parsed = _try_loads(variant)
            if parsed is not None:
                return parsed

    return {}


def judge_with_gemma_google(
    *,
    system_prompt: str,
    user_prompt: str,
    model_id: str = "gemma-4-31b-it",
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> dict:
    """Run a strict-JSON evaluation prompt through Gemma on Google AI Studio
    and return the parsed JSON object. Raises on auth/transport errors so the
    caller can decide how to recover."""
    if not _GOOGLE_AI_API_KEY:
        raise RuntimeError("GOOGLE_AI_STUDIO_API_KEY is not set in environment")

    client = OpenAI(
        api_key=_GOOGLE_AI_API_KEY,
        base_url=_GOOGLE_AI_BASE_URL,
    )

    # Gemma on AI Studio doesn't support a separate `system` role reliably —
    # fold the system prompt into the user turn.
    merged = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"

    completion = client.chat.completions.create(
        model=model_id,
        temperature=temperature,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": merged}],
    )

    decoded = completion.choices[0].message.content or ""

    print("=== GEMMA JUDGE RAW OUTPUT ===")
    print(decoded)
    print("==============================")

    parsed = _extract_json(decoded)
    if isinstance(parsed, dict):
        return parsed
    if isinstance(parsed, list):
        return {"results": parsed}
    return {}


def generate_questions_with_gemma_google(
    *,
    job_description: str,
    resume_text: str,
    question_count: int = 5,
    model_id: str = "gemma-4-31b-it",
) -> dict:
    try:
        if not _GOOGLE_AI_API_KEY:
            raise RuntimeError(
                "GOOGLE_AI_STUDIO_API_KEY is not set in environment"
            )

        client = OpenAI(
            api_key=_GOOGLE_AI_API_KEY,
            base_url=_GOOGLE_AI_BASE_URL,
        )

        user_text = f"""You are an interview-question generation system.

Return ONLY valid JSON. Do not include markdown. Do not include explanations.

Generate exactly {question_count} interview questions.

JSON format:
{{
  "questions": [
    {{
      "prompt": "string",
      "type": "behavioral",
      "time_limit_sec": 120
    }}
  ]
}}

Allowed type values: behavioral, technical, screening, custom

Job Description:
{job_description}

Candidate Resume:
{resume_text}"""

        completion = client.chat.completions.create(
            model=model_id,
            temperature=0.5,
            max_tokens=2048,
            messages=[{"role": "user", "content": user_text}],
        )

        decoded = completion.choices[0].message.content or ""

        print("=== GEMMA (GOOGLE AI STUDIO) RAW OUTPUT ===")
        print(decoded)
        print("===========================================")

        parsed = _extract_json(decoded)

        if isinstance(parsed, dict):
            questions = parsed.get("questions", [])
        elif isinstance(parsed, list):
            questions = parsed
        else:
            questions = []

        clean_questions = []

        for q in questions:
            if not isinstance(q, dict):
                continue

            question_prompt = str(q.get("prompt", "")).strip()
            if not question_prompt:
                continue

            q_type = str(q.get("type", "custom")).lower().strip()
            if q_type not in {"behavioral", "technical", "screening", "custom"}:
                q_type = "custom"

            try:
                time_limit = int(q.get("time_limit_sec", 120))
            except Exception:
                time_limit = 120

            clean_questions.append({
                "prompt": question_prompt,
                "type": q_type,
                "time_limit_sec": max(60, min(180, time_limit)),
            })

        result = {
            "model": model_id,
            "provider": "google_ai_studio",
            "questions": clean_questions[:question_count],
            "generation_error": None if clean_questions else "No valid questions parsed from Gemma output.",
        }
        if not clean_questions:
            # Surface the raw text so the caller (and Swagger) can see exactly
            # what Gemma returned when parsing fails.
            result["raw_output"] = decoded
        return result

    except Exception as exc:
        return {
            "model": model_id,
            "provider": "google_ai_studio",
            "questions": [],
            "generation_error": str(exc),
        }
