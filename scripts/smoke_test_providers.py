"""Phase 0 smoke test — see 代码构建计划.md "Phase 0". Not part of the production
pipeline (src/orchestrator.py never imports this); it is the one-time/occasional check
that pins down the things 资料.md §2.5 flagged as "must verify empirically":

1. Which Intern-S2 base-url host actually answers (chat. vs internlm.).
2. Where the chain-of-thought lands in the response (reasoning_content vs a <think>
   tag inside content, vs nowhere visible).
3. That tool_calls really come back as valid-JSON arguments.
4. Sciverse and MinerU auth/connectivity.
5. gpt-image-2's actual response field (b64_json vs url) for image_tools.py.

Every check is wrapped so one failure never prevents the rest from running — the
point of this script is to produce a complete diagnostic picture in one pass, not to
fail fast.

Run with: /c/Users/lenovo/.conda/envs/ailab/python.exe scripts/smoke_test_providers.py
"""
from __future__ import annotations

import asyncio
import base64
import json
import time
from pathlib import Path
from typing import Any

import httpx

from config.settings import GptImageSettings, HarnessSettings, InternS2Settings
from src.providers.intern_s2 import InternS2Provider

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "runs" / "dev-phase0"

SCIVERSE_BASE_URL = "https://api.sciverse.space"
MINERU_BASE_URL = "https://mineru.net/api/v4"

GET_CURRENT_TIME_TOOL = {
    "type": "function",
    "function": {
        "name": "get_current_time",
        "description": "Returns the current time in a given IANA timezone.",
        "parameters": {
            "type": "object",
            "properties": {
                "timezone": {"type": "string", "description": "IANA timezone, e.g. 'Asia/Shanghai'"}
            },
            "required": ["timezone"],
        },
    },
}


def save_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def safe_response_body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return {"raw_text": response.text[:2000]}


def truncate_long_strings(obj: Any, limit: int = 200) -> Any:
    """So phase0_log.json / *_response.json stay human-readable even if a field
    (e.g. a base64 image) is huge."""
    if isinstance(obj, str):
        if len(obj) > limit:
            return f"<{len(obj)} chars elided>"
        return obj
    if isinstance(obj, dict):
        return {k: truncate_long_strings(v, limit) for k, v in obj.items()}
    if isinstance(obj, list):
        return [truncate_long_strings(v, limit) for v in obj]
    return obj


def detect_cot_location(message: dict[str, Any]) -> str:
    reasoning = message.get("reasoning_content")
    if isinstance(reasoning, str) and reasoning.strip():
        return "reasoning_content field"
    content = message.get("content") or ""
    if isinstance(content, str) and "<think>" in content:
        return "content field, <think>...</think> tag"
    return "not detected in message.reasoning_content or content <think> tag"


def build_alternate_intern_settings(settings: InternS2Settings) -> InternS2Settings:
    """资料.md §2.5 item 1: chat.intern-ai.org.cn and internlm.intern-ai.org.cn are
    suspected aliases of each other but only one may actually be live for a given
    account. Swap host so the caller can retry once before giving up."""
    if "chat.intern-ai.org.cn" in settings.base_url:
        alt_url = settings.base_url.replace("chat.intern-ai.org.cn", "internlm.intern-ai.org.cn")
    elif "internlm.intern-ai.org.cn" in settings.base_url:
        alt_url = settings.base_url.replace("internlm.intern-ai.org.cn", "chat.intern-ai.org.cn")
    else:
        alt_url = settings.base_url
    return InternS2Settings(api_key=settings.api_key, base_url=alt_url, model=settings.model)


async def check_intern_basic_chat(intern_settings: InternS2Settings) -> dict[str, Any]:
    provider = InternS2Provider(intern_settings)
    host_used = intern_settings.base_url
    try:
        resp = await provider.chat(messages=[{"role": "user", "content": "AGI is?"}], max_tokens=512)
    except Exception as primary_err:
        alt_settings = build_alternate_intern_settings(intern_settings)
        if alt_settings.base_url == intern_settings.base_url:
            raise
        print(
            f"[Phase 0] intern_basic_chat primary host failed ({primary_err!r}), "
            f"retrying with alternate host {alt_settings.base_url}"
        )
        provider = InternS2Provider(alt_settings)
        resp = await provider.chat(messages=[{"role": "user", "content": "AGI is?"}], max_tokens=512)
        host_used = alt_settings.base_url

    cot_location = detect_cot_location(resp.message)
    save_json(
        OUT_DIR / "intern_s2_raw_response.json",
        {"host_used": host_used, "finish_reason": resp.finish_reason, "message": resp.message, "usage": resp.usage},
    )
    print(f"[Phase 0] intern_basic_chat -> ok, host={host_used}, finish_reason={resp.finish_reason}, cot_location={cot_location}")
    return {"ok": True, "host_used": host_used, "finish_reason": resp.finish_reason, "cot_location": cot_location}


async def check_intern_tool_call(intern_settings: InternS2Settings, host_used: str) -> dict[str, Any]:
    settings = intern_settings if intern_settings.base_url == host_used else InternS2Settings(
        api_key=intern_settings.api_key, base_url=host_used, model=intern_settings.model
    )
    provider = InternS2Provider(settings)
    messages = [
        {"role": "system", "content": "You are a helpful assistant. Use tools when they help answer the question."},
        {"role": "user", "content": "What time is it right now in Shanghai? Use the get_current_time tool to find out."},
    ]
    resp = await provider.chat(messages=messages, tools=[GET_CURRENT_TIME_TOOL], max_tokens=1024)
    tool_calls = resp.message.get("tool_calls") or []
    args_valid_json = False
    if tool_calls:
        try:
            json.loads(tool_calls[0]["function"]["arguments"])
            args_valid_json = True
        except Exception:
            args_valid_json = False
    save_json(
        OUT_DIR / "intern_s2_tool_call_response.json",
        {
            "finish_reason": resp.finish_reason,
            "message": resp.message,
            "usage": resp.usage,
            "tool_call_arguments_valid_json": args_valid_json,
        },
    )
    print(
        f"[Phase 0] intern_tool_call -> ok, finish_reason={resp.finish_reason}, "
        f"num_tool_calls={len(tool_calls)}, args_valid_json={args_valid_json}"
    )
    return {
        "ok": bool(tool_calls) and args_valid_json,
        "finish_reason": resp.finish_reason,
        "num_tool_calls": len(tool_calls),
        "args_valid_json": args_valid_json,
    }


async def check_sciverse_meta_catalog(sciverse_token: str) -> dict[str, Any]:
    url = f"{SCIVERSE_BASE_URL}/meta-catalog"
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, headers={"Authorization": f"Bearer {sciverse_token}"})
    body = safe_response_body(r)
    save_json(OUT_DIR / "sciverse_meta_catalog.json", {"status_code": r.status_code, "body": body})
    ok = r.status_code == 200
    print(f"[Phase 0] sciverse_meta_catalog -> {'ok' if ok else 'fail'}, status={r.status_code}")
    return {"ok": ok, "status_code": r.status_code}


async def check_mineru_probe(mineru_token: str) -> dict[str, Any]:
    url = f"{MINERU_BASE_URL}/extract-results/batch/dummy-batch-id-phase0"
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, headers={"Authorization": f"Bearer {mineru_token}"})
    body = safe_response_body(r)
    save_json(OUT_DIR / "mineru_probe_response.json", {"status_code": r.status_code, "body": body})
    # A business error code (e.g. -60012 task not found) on a 200 response means
    # auth+routing are correct — that IS the pass condition here, per 资料.md §9.
    business_code = body.get("code") if isinstance(body, dict) else None
    ok = r.status_code == 200
    print(f"[Phase 0] mineru_probe -> {'ok' if ok else 'fail'}, status={r.status_code}, body_code={business_code}")
    return {"ok": ok, "status_code": r.status_code, "business_code": business_code}


async def check_gpt_image_generation(settings: GptImageSettings) -> dict[str, Any]:
    url = f"{settings.base_url.rstrip('/')}/v1/images/generations"
    payload = {
        "model": settings.model,
        "prompt": "a simple blue circle on a plain white background, flat vector style, no text",
        "size": "1024x1024",
        "n": 1,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.api_key}", "Content-Type": "application/json"},
            json=payload,
        )
    body = safe_response_body(r)
    field_used = None
    image_bytes: bytes | None = None
    if r.status_code == 200 and isinstance(body, dict):
        data = body.get("data") or []
        if data:
            item = data[0]
            if "b64_json" in item and item["b64_json"]:
                field_used = "b64_json"
                image_bytes = base64.b64decode(item["b64_json"])
            elif "url" in item and item["url"]:
                field_used = "url"
                async with httpx.AsyncClient(timeout=60) as client2:
                    img_r = await client2.get(item["url"])
                    image_bytes = img_r.content

    save_json(
        OUT_DIR / "gpt_image_test_response_meta.json",
        {"status_code": r.status_code, "field_used": field_used, "body_preview": truncate_long_strings(body)},
    )
    if image_bytes:
        (OUT_DIR / "gpt_image_test.png").write_bytes(image_bytes)

    ok = r.status_code == 200 and image_bytes is not None
    print(f"[Phase 0] gpt_image_generation -> {'ok' if ok else 'fail'}, status={r.status_code}, field_used={field_used}")
    return {"ok": ok, "status_code": r.status_code, "field_used": field_used}


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    checks: dict[str, Any] = {}

    harness_settings = HarnessSettings.from_env()
    intern_settings = InternS2Settings.from_env()

    try:
        checks["intern_s2_basic_chat"] = await check_intern_basic_chat(intern_settings)
        host_used = checks["intern_s2_basic_chat"]["host_used"]
    except Exception as e:
        print(f"[Phase 0] intern_basic_chat -> fail, {e!r}")
        checks["intern_s2_basic_chat"] = {"ok": False, "error": repr(e)}
        host_used = intern_settings.base_url

    try:
        checks["intern_s2_tool_call"] = await check_intern_tool_call(intern_settings, host_used)
    except Exception as e:
        print(f"[Phase 0] intern_tool_call -> fail, {e!r}")
        checks["intern_s2_tool_call"] = {"ok": False, "error": repr(e)}

    try:
        checks["sciverse_meta_catalog"] = await check_sciverse_meta_catalog(harness_settings.sciverse_token)
    except Exception as e:
        print(f"[Phase 0] sciverse_meta_catalog -> fail, {e!r}")
        checks["sciverse_meta_catalog"] = {"ok": False, "error": repr(e)}

    try:
        checks["mineru_probe"] = await check_mineru_probe(harness_settings.mineru_token)
    except Exception as e:
        print(f"[Phase 0] mineru_probe -> fail, {e!r}")
        checks["mineru_probe"] = {"ok": False, "error": repr(e)}

    try:
        gpt_image_settings = GptImageSettings.from_env()
        checks["gpt_image_generation"] = await check_gpt_image_generation(gpt_image_settings)
    except Exception as e:
        print(f"[Phase 0] gpt_image_generation -> fail, {e!r}")
        checks["gpt_image_generation"] = {"ok": False, "error": repr(e)}

    save_json(
        OUT_DIR / "phase0_log.json",
        {
            "phase": 0,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": (
                "Intern-S2 basic chat + tool-call probe, Sciverse /meta-catalog, "
                "MinerU /extract-results/batch probe, gpt-image-2 /v1/images/generations"
            ),
            "outputs_summary": checks,
            "success": all(c.get("ok") for c in checks.values()),
        },
    )
    print(f"[Phase 0] all checks complete, success={all(c.get('ok') for c in checks.values())}")


if __name__ == "__main__":
    asyncio.run(main())
