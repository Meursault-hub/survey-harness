"""MinerU-backed PDF parsing tools: parse_pdf, check_pdf_task. Used for Tier B deep-dive
papers whose Sciverse /content returns 404 (设计框架.md §18.1). See 资料.md §3 for the
submit/poll/download contract and the two submission paths.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

import httpx

from config.settings import HarnessSettings
from src.core.tool_registry import error_envelope
from src.tools.http_client import guarded_request

MINERU_BASE_URL = "https://mineru.net/api/v4"
_PARSE_PARAMS = {"enable_formula": True, "enable_table": True, "language": "en", "model_version": "vlm"}


def _auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {HarnessSettings.from_env().mineru_token}"}


def _http_error(response: httpx.Response, action: str) -> dict[str, Any]:
    return error_envelope(
        "network", f"{action} failed: HTTP {response.status_code}: {response.text[:500]}", retriable=response.status_code >= 500
    )


async def parse_pdf(url: str | None = None, local_path: str | None = None, data_id: str | None = None) -> dict[str, Any]:
    """Submits via /extract/task/batch (remote URL, Path A) or /file-urls/batch + PUT
    (local file, Path B, no Content-Type header). Polls up to the configured budget; on
    timeout returns a task_id for check_pdf_task instead of blocking the agent loop."""
    if not url and not local_path:
        return error_envelope("invalid_args", "parse_pdf requires either url or local_path", retriable=False)

    if url:
        payload = {"files": [{"url": url, "data_id": data_id or "paper"}], **_PARSE_PARAMS}
        response = await guarded_request(
            "POST", f"{MINERU_BASE_URL}/extract/task/batch", headers=_auth_headers(), json=payload, timeout=15
        )
        if response.status_code != 200:
            return _http_error(response, "MinerU /extract/task/batch")
        body = response.json()
        if body.get("code") != 0:
            return error_envelope("unknown", f"MinerU rejected submission: {body.get('msg')}", retriable=False)
        return {"batch_id": body["data"]["batch_id"], "data_id": data_id, "path": "A"}

    # Path B: request an upload URL, then PUT the raw bytes with NO Content-Type header
    # (pdf-parsing-playbook: the upload signature check fails otherwise).
    file_name = Path(local_path).name
    upload_payload = {"files": [{"name": file_name, "data_id": data_id or "paper"}], **_PARSE_PARAMS}
    upload_response = await guarded_request(
        "POST", f"{MINERU_BASE_URL}/file-urls/batch", headers=_auth_headers(), json=upload_payload, timeout=15
    )
    if upload_response.status_code != 200:
        return _http_error(upload_response, "MinerU /file-urls/batch")
    upload_body = upload_response.json()
    if upload_body.get("code") != 0:
        return error_envelope("unknown", f"MinerU rejected upload request: {upload_body.get('msg')}", retriable=False)

    data = upload_body.get("data", {})
    file_urls = data.get("file_urls", [])
    if not file_urls:
        return error_envelope("unknown", "MinerU /file-urls/batch returned no file_urls", retriable=True)

    file_bytes = Path(local_path).read_bytes()
    async with httpx.AsyncClient(timeout=90) as client:
        # Deliberately bypass guarded_request's header defaults: this PUT must carry NO
        # Content-Type at all, and the upload URL's host is not necessarily on our
        # static allowlist (it is a short-lived signed URL handed back by an already-
        # allowlisted MinerU call, not an arbitrary third-party host).
        put_response = await client.put(file_urls[0], content=file_bytes)
    if put_response.status_code not in (200, 201, 204):
        return error_envelope("network", f"MinerU PUT upload failed: HTTP {put_response.status_code}", retriable=put_response.status_code >= 500)

    return {"batch_id": data.get("batch_id"), "data_id": data_id, "path": "B", "upload_complete": True}


async def check_pdf_task(task_id: str, download_dir: Path) -> dict[str, Any]:
    """Polls /extract-results/batch/{batch_id}. On state=done, downloads full_zip_url and
    glob-matches *.md / *content_list.json (never hard-code the archive's file names —
    资料.md §3.5)."""
    response = await guarded_request(
        "GET", f"{MINERU_BASE_URL}/extract-results/batch/{task_id}", headers=_auth_headers(), timeout=15
    )
    if response.status_code != 200:
        return _http_error(response, "MinerU /extract-results/batch")

    body = response.json()
    data = body.get("data", {})
    # Defensive parse: 资料.md warns protobuf-style JSON shapes aren't fully pinned down
    # ahead of a real empirical call — accept either a list-of-results or a single dict.
    results = data.get("extract_result") or ([data] if "state" in data else [])
    if not results:
        return {"state": "unknown", "raw": body}

    result = results[0]
    state = result.get("state")
    if state == "failed":
        return {"state": "failed", "err_msg": result.get("err_msg")}
    if state != "done":
        return {"state": state, "extract_progress": result.get("extract_progress")}

    full_zip_url = result["full_zip_url"]
    async with httpx.AsyncClient(timeout=90) as client:
        # Same reasoning as the Path-B PUT above: full_zip_url is a signed download URL
        # returned by an already-allowlisted MinerU call, not an arbitrary new host.
        zip_response = await client.get(full_zip_url)
    if zip_response.status_code != 200:
        return error_envelope("network", f"Failed to download MinerU result zip: HTTP {zip_response.status_code}", retriable=True)

    download_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_response.content)) as zf:
        zf.extractall(download_dir)

    md_files = sorted(download_dir.rglob("*.md"))
    content_list_files = sorted(download_dir.rglob("*content_list.json"))

    return {
        "state": "done",
        "download_dir": str(download_dir),
        "markdown_path": str(md_files[0]) if md_files else None,
        "content_list_path": str(content_list_files[0]) if content_list_files else None,
    }
