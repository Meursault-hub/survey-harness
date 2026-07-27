"""generate_research_figure — the ONE place gpt-image-2 is called from. See 设计框架.md
§11.1 for why this is a tool (like sciverse_tools/mineru_tools) and not a ModelProvider:
it renders pixels from an already-assembled text prompt, it does not reason, plan, or
generate the survey's actual content. All of that stays on Intern-S2-Preview.

Confirmed contract (Phase 0 smoke test, see LESSONS.md item 5 and
runs/dev-phase0/gpt_image_test_response_meta.json): packyapi.com is an OpenAI-compatible
gateway; `POST /v1/images/generations` with `{model, prompt, size, n}` returns
`{data: [{url}], quality, background, output_format, usage}` — the image comes back as
a `url` to download, NOT `b64_json`. Implement against `url` first; only fall back to
`b64_json` if a future response omits `url` (defensive, not the observed default).
"""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import httpx

from config.settings import GptImageSettings
from src.core.tool_registry import error_envelope


async def generate_research_figure(
    prompt: str,
    output_path: Path,
    size: str = "1536x1024",
    settings: GptImageSettings | None = None,
) -> dict[str, Any]:
    """POSTs `prompt` (already fully assembled by the Illustrator agent — see
    skills/research-figure-generation/SKILL.md) to gpt-image-2, writes the resulting
    image to `output_path` (must resolve inside runs/{run_id}/figures/, enforced by
    src/sandbox/fs_guard.py before this is ever called), and returns the §4.2 error
    envelope shape on failure. Never retries with the same prompt automatically — a
    failure is handed back to the Illustrator agent loop to decide whether to revise
    the prompt (see 设计框架.md §17 gpt-image-2 fault table)."""
    settings = settings or GptImageSettings.from_env()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    endpoint = settings.base_url.rstrip("/") + "/v1/images/generations"
    headers = {"Authorization": f"Bearer {settings.api_key}", "Content-Type": "application/json"}
    payload = {"model": settings.model, "prompt": prompt, "size": size, "n": 1}
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            response = await client.post(endpoint, headers=headers, json=payload)
            if response.status_code == 429:
                return error_envelope("rate_limited", response.text[:1000], retriable=True)
            if response.status_code >= 400:
                return error_envelope("network", response.text[:1000], retriable=response.status_code >= 500)
            obj = response.json()
            data = (obj.get("data") or [{}])[0]
            if data.get("url"):
                image_response = await client.get(data["url"])
                if image_response.status_code >= 400:
                    return error_envelope("network", image_response.text[:1000], retriable=True)
                output_path.write_bytes(image_response.content)
            elif data.get("b64_json"):
                output_path.write_bytes(base64.b64decode(data["b64_json"]))
            else:
                return error_envelope("unknown", "image response omitted both url and b64_json", retriable=False)
        except httpx.TimeoutException as e:
            return error_envelope("timeout", repr(e), retriable=True)
        except Exception as e:  # noqa: BLE001 - tool boundary returns envelopes
            return error_envelope("unknown", repr(e), retriable=True)
    return {
        "ok": True,
        "path": str(output_path),
        "bytes": output_path.stat().st_size,
        "size": size,
        "model": settings.model,
    }
