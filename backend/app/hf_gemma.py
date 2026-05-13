import json
import os
import re
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

# Gated Gemma models require a HuggingFace token with access granted.
# Set HF_TOKEN in your .env file.
_HF_TOKEN = os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN")


def _extract_json(text: str):
    text = text.strip()

    try:
        return json.loads(text)
    except Exception:
        pass

    obj_match = re.search(r"\{.*\}", text, re.DOTALL)
    if obj_match:
        try:
            return json.loads(obj_match.group(0))
        except Exception:
            pass

    list_match = re.search(r"\[.*\]", text, re.DOTALL)
    if list_match:
        try:
            return json.loads(list_match.group(0))
        except Exception:
            pass

    return {}


def _is_gemma4(model_id: str) -> bool:
    return "gemma-4" in model_id.lower()


def generate_questions_with_gemma4_hf(
    *,
    job_description: str,
    resume_text: str,
    question_count: int = 5,
    model_id: str = "google/gemma-4-E2B-it",
) -> dict:
    try:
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

        if _is_gemma4(model_id):
            # Gemma 4 is multimodal (vision tower + LM). AutoModelForCausalLM
            # only maps the LM head, leaving the rest on the `meta` device and
            # blowing up later with "Tensor.item() cannot be called on meta
            # tensors". AutoModelForImageTextToText loads the full graph.
            from transformers import AutoProcessor, AutoModelForImageTextToText

            processor = AutoProcessor.from_pretrained(
                model_id, token=_HF_TOKEN
            )
            target_device = "cuda" if torch.cuda.is_available() else "cpu"
            load_dtype = torch.bfloat16 if target_device == "cuda" else torch.float32
            model = AutoModelForImageTextToText.from_pretrained(
                model_id,
                token=_HF_TOKEN,
                torch_dtype=load_dtype,
                low_cpu_mem_usage=True,
            ).to(target_device)

            messages = [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": user_text}],
                }
            ]

            raw_inputs = processor.apply_chat_template(
                messages,
                add_generation_prompt=True,
                tokenize=True,
                return_tensors="pt",
                return_dict=True,
            )

            # Gemma4Processor includes image keys (pixel_values, etc.) as empty
            # lists when no image is passed — passing them to generate() causes
            # "'list' object has no attribute 'keys'". Only pass actual tensors.
            inputs = {
                k: v.to(model.device)
                for k, v in raw_inputs.items()
                if isinstance(v, torch.Tensor)
            }

            tokenizer = getattr(processor, "tokenizer", processor)

        else:
            # Gemma 3 and earlier — plain AutoTokenizer + AutoModelForCausalLM
            tokenizer = AutoTokenizer.from_pretrained(
                model_id, token=_HF_TOKEN
            )
            model = AutoModelForCausalLM.from_pretrained(
                model_id,
                token=_HF_TOKEN,
                torch_dtype=torch.bfloat16,
                device_map="auto",
            )

            messages = [{"role": "user", "content": user_text}]
            prompt = tokenizer.apply_chat_template(
                messages,
                add_generation_prompt=True,
                tokenize=False,
            )
            inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

        input_len = inputs["input_ids"].shape[-1]
        eos_id = getattr(tokenizer, "eos_token_id", None)

        with torch.no_grad():
            output = model.generate(
                **inputs,
                max_new_tokens=900,
                do_sample=False,
                pad_token_id=eos_id,
            )

        decoded = tokenizer.decode(
            output[0][input_len:],
            skip_special_tokens=True,
        )

        print("=== GEMMA RAW OUTPUT ===")
        print(decoded)
        print("========================")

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

        return {
            "model": model_id,
            "provider": "huggingface",
            "questions": clean_questions[:question_count],
            "generation_error": None if clean_questions else "No valid questions parsed from Gemma output.",
        }

    except Exception as exc:
        return {
            "model": model_id,
            "provider": "huggingface",
            "questions": [],
            "generation_error": str(exc),
        }
