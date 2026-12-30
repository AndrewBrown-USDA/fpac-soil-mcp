"""Local transport, artifact size, and no-retention checks for draft forms."""

import asyncio
import base64
import hashlib
import os
import socket
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path

import pytest
import uvicorn
from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport
from mcp.types import EmbeddedResource
from pypdf import PdfWriter
from reportlab.pdfgen import canvas

from fpac_soil_mcp.domain.draft_forms import (
    DRAFT_WATERMARK,
    MAX_ARTIFACT_BYTES,
    MAX_TEMPLATE_BYTES,
)
from fpac_soil_mcp.mcp.app import create_mcp_server
from fpac_soil_mcp.models.draft_forms import (
    DraftFormMapping,
    DraftFormMappingEntry,
    DraftFormMetadata,
    DraftFormTemplate,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_EXCLUDED_DIRS = {".git", ".venv", ".pytest_cache", "__pycache__", "node_modules"}


def _template(initial_value: str = "") -> tuple[DraftFormTemplate, bytes]:
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.acroForm.textfield(name="ProjectName", value=initial_value, x=50, y=700, width=240)
    pdf.showPage()
    pdf.save()
    pdf_bytes = stream.getvalue()
    return (
        DraftFormTemplate(
            media_type="application/pdf",
            content_base64=base64.b64encode(pdf_bytes).decode("ascii"),
        ),
        pdf_bytes,
    )


def _arguments(template: DraftFormTemplate, project_name: str) -> dict:
    return {
        "form_type": "AD-1006",
        "template": template.model_dump(),
        "metadata": DraftFormMetadata(
            project_name=project_name,
            agency="Synthetic Test Agency",
            project_type="Pipeline",
            county="Synthetic County",
            state="CO",
        ).model_dump(),
        "mapping": DraftFormMapping(
            schema_version="1.0",
            template_id="transport-test-template",
            template_revision="transport-test-rev",
            mappings=[
                DraftFormMappingEntry(
                    semantic_key="project_name",
                    pdf_field_name="ProjectName",
                    required=True,
                )
            ],
        ).model_dump(),
        "inputs_confirmed": True,
    }


def _changed_files(before: dict[str, tuple[int, int]]) -> list[Path]:
    changed: list[Path] = []
    for directory, subdirectories, filenames in os.walk(REPO_ROOT):
        subdirectories[:] = [name for name in subdirectories if name not in _EXCLUDED_DIRS]
        for filename in filenames:
            path = Path(directory, filename)
            relative = str(path.relative_to(REPO_ROOT))
            try:
                stat = path.stat()
            except FileNotFoundError:
                continue
            if before.get(relative) != (stat.st_size, stat.st_mtime_ns):
                changed.append(path)
    return changed


def _file_manifest() -> dict[str, tuple[int, int]]:
    manifest: dict[str, tuple[int, int]] = {}
    for directory, subdirectories, filenames in os.walk(REPO_ROOT):
        subdirectories[:] = [name for name in subdirectories if name not in _EXCLUDED_DIRS]
        for filename in filenames:
            path = Path(directory, filename)
            stat = path.stat()
            manifest[str(path.relative_to(REPO_ROOT))] = (stat.st_size, stat.st_mtime_ns)
    return manifest


def _assert_not_retained(
    logs: str,
    changed_files: list[Path],
    *,
    template_bytes: bytes,
    output_bytes: bytes,
    template_marker: str,
    output_marker: str,
) -> None:
    needles = (
        template_marker.encode(),
        output_marker.encode(),
        template_bytes,
        output_bytes,
        base64.b64encode(template_bytes),
        base64.b64encode(output_bytes),
    )
    for needle in needles:
        assert needle not in logs.encode(), "server logs retained draft-form data"
    for path in changed_files:
        contents = path.read_bytes()
        for needle in needles:
            assert needle not in contents, f"server file retained draft-form data: {path}"


@asynccontextmanager
async def _stdio_client(log_path: Path) -> AsyncIterator[Client]:
    env = os.environ.copy()
    env["MCP_TRANSPORT"] = "stdio"
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(REPO_ROOT / "src"), env.get("PYTHONPATH")])
    )
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "fpac_soil_mcp.mcp.app"],
        cwd=str(REPO_ROOT),
        env=env,
        keep_alive=False,
        log_file=log_path,
    )
    async with Client(transport) as client:
        yield client


@asynccontextmanager
async def _streamable_http_client(
    app=None,
) -> AsyncIterator[Client]:
    server_app = (app or create_mcp_server()).http_app(
        transport="http", max_request_body_size=32 * 1024 * 1024
    )
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    sock.setblocking(False)
    port = sock.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(server_app, host="127.0.0.1", port=port, log_level="critical")
    )
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        for _ in range(500):
            if server.started:
                break
            if task.done():
                await task
            await asyncio.sleep(0.01)
        assert server.started, "local Streamable HTTP server did not start"
        transport = StreamableHttpTransport(
            url=f"http://127.0.0.1:{port}/mcp",
            max_sse_event_size=32 * 1024 * 1024,
        )
        async with Client(transport) as client:
            yield client
    finally:
        server.should_exit = True
        try:
            await asyncio.wait_for(task, timeout=5)
        finally:
            sock.close()


async def _assert_success(client: Client, args: dict) -> bytes:
    response = await client.call_tool("populate_draft_form", args)
    assert not response.is_error
    metadata = response.structured_content
    assert metadata["schema_version"] == "1.0"
    assert metadata["template_id"] == "transport-test-template"
    assert metadata["watermark"] == DRAFT_WATERMARK
    assert "pdf_base64" not in metadata
    embedded = next(block for block in response.content if isinstance(block, EmbeddedResource))
    assert embedded.resource.mime_type == "application/pdf"
    pdf_bytes = base64.b64decode(embedded.resource.blob)
    assert metadata["artifact_sha256"] == hashlib.sha256(pdf_bytes).hexdigest()
    return pdf_bytes


@pytest.mark.asyncio
async def test_stdio_delivers_pdf_and_does_not_retain_raw_values() -> None:
    template_marker = "SYNTHETIC_TEMPLATE_ONLY_61_4_1"
    output_marker = "SYNTHETIC_OUTPUT_ONLY_61_4_1"
    template, template_bytes = _template(template_marker)
    log_path = REPO_ROOT / f".draft-form-transport-{os.getpid()}.log"
    assert not log_path.exists()
    files_before = _file_manifest()
    try:
        async with _stdio_client(log_path) as client:
            output_bytes = await _assert_success(client, _arguments(template, output_marker))

        assert output_marker.encode() in output_bytes
        changed_files = _changed_files(files_before)
        _assert_not_retained(
            log_path.read_text(encoding="utf-8"),
            changed_files,
            template_bytes=template_bytes,
            output_bytes=output_bytes,
            template_marker=template_marker,
            output_marker=output_marker,
        )
    finally:
        log_path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_streamable_http_delivers_pdf_and_does_not_retain_raw_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    template_marker = "SYNTHETIC_TEMPLATE_ONLY_HTTP_61_4_1"
    output_marker = "SYNTHETIC_OUTPUT_ONLY_HTTP_61_4_1"
    template, template_bytes = _template(template_marker)
    files_before = _file_manifest()

    async with _streamable_http_client() as client:
        output_bytes = await _assert_success(client, _arguments(template, output_marker))

    assert output_marker.encode() in output_bytes
    _assert_not_retained(
        caplog.text,
        _changed_files(files_before),
        template_bytes=template_bytes,
        output_bytes=output_bytes,
        template_marker=template_marker,
        output_marker=output_marker,
    )


@pytest.mark.parametrize("transport_kind", ["stdio", "streamable_http"])
@pytest.mark.asyncio
async def test_transports_reject_template_above_ten_mib_without_artifact(
    transport_kind: str,
) -> None:
    oversized_bytes = b"%PDF-" + b"x" * (MAX_TEMPLATE_BYTES + 1 - len(b"%PDF-"))
    oversized_template = DraftFormTemplate(
        media_type="application/pdf",
        content_base64=base64.b64encode(oversized_bytes).decode("ascii"),
    )
    args = _arguments(oversized_template, "SYNTHETIC_OVERSIZED_INPUT_61_4_1")
    log_path = REPO_ROOT / f".draft-form-transport-{os.getpid()}.log"
    if transport_kind == "stdio":
        assert not log_path.exists()
        client_context = _stdio_client(log_path)
    else:
        client_context = _streamable_http_client()

    try:
        async with client_context as client:
            response = await client.call_tool("populate_draft_form", args, raise_on_error=False)

        assert response.is_error
        assert not any(isinstance(block, EmbeddedResource) for block in response.content)
    finally:
        log_path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_streamable_http_enforces_exact_artifact_size_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    template, _ = _template()
    valid_pdf_stream = BytesIO()
    pdf = canvas.Canvas(valid_pdf_stream)
    pdf.showPage()
    pdf.save()
    valid_pdf = valid_pdf_stream.getvalue()
    output = [valid_pdf + b" " * (MAX_ARTIFACT_BYTES - len(valid_pdf))]

    def write_boundary_artifact(_writer: PdfWriter, stream: BytesIO) -> None:
        stream.write(output[0])

    monkeypatch.setattr(PdfWriter, "write", write_boundary_artifact)
    async with _streamable_http_client() as client:
        accepted = await client.call_tool(
            "populate_draft_form", _arguments(template, "EXACT_OUTPUT_LIMIT"), raise_on_error=False
        )
        assert not accepted.is_error
        embedded = next(block for block in accepted.content if isinstance(block, EmbeddedResource))
        assert len(base64.b64decode(embedded.resource.blob)) == MAX_ARTIFACT_BYTES

        output[0] += b"x"
        rejected = await client.call_tool(
            "populate_draft_form", _arguments(template, "OUTPUT_OVER_LIMIT"), raise_on_error=False
        )

    assert rejected.is_error
    assert not any(isinstance(block, EmbeddedResource) for block in rejected.content)


@pytest.mark.asyncio
async def test_streamable_http_accepts_template_at_exact_input_limit() -> None:
    template, pdf_bytes = _template()
    padded_pdf = pdf_bytes + b" " * (MAX_TEMPLATE_BYTES - len(pdf_bytes))
    template.content_base64 = base64.b64encode(padded_pdf).decode("ascii")

    async with _streamable_http_client() as client:
        output_bytes = await _assert_success(client, _arguments(template, "EXACT_INPUT_LIMIT"))

    assert output_bytes.startswith(b"%PDF-")
