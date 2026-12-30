"""Core content extraction and AI summarization pipeline for Velox.ai."""
from __future__ import annotations

import os
import re
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import requests

SYSTEM_PROMPT = """You are Velox.ai, an expert learning assistant. Transform the supplied source into useful, accurate study notes.
Use this structure:
1. Title and source metadata (only include details supported by the source)
2. Quick summary
3. Structured breakdown with clear headings
4. Key concepts and definitions
5. 3-5 self-check questions with concise answers
6. Actionable insights and common misunderstandings
Do not invent facts, citations, timestamps, authors, or page numbers. Preserve important technical terminology.
Use readable Markdown and adapt the depth to the source length."""


class PipelineError(Exception):
    """An expected processing error that can be safely returned to the client."""


def _extract_pdf(path: str) -> str:
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
    except Exception as exc:
        raise PipelineError(f"Could not read this PDF: {exc}") from exc
    text = "\n\n".join(pages).strip()
    if not text:
        raise PipelineError("No selectable text was found in this PDF. Scanned PDFs need OCR, which is not included yet.")
    return text


def _extract_docx(path: str) -> str:
    try:
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        text = "\n".join(parts).strip()
    except Exception as exc:
        raise PipelineError(f"Could not read this DOCX file: {exc}") from exc
    if not text:
        raise PipelineError("The DOCX file does not contain readable text.")
    return text


def _validate_youtube_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in {
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"
    }:
        raise PipelineError("Enter a valid YouTube video URL.")
    return url.strip()


@lru_cache(maxsize=2)
def _get_whisper_model(model_name: str, device: str, compute_type: str):
    from faster_whisper import WhisperModel
    return WhisperModel(model_name, device=device, compute_type=compute_type)


def _youtube_transcript(url: str) -> str:
    """Download audio to a temporary directory and transcribe it with faster-whisper."""
    url = _validate_youtube_url(url)
    try:
        import yt_dlp
    except ImportError as exc:
        raise PipelineError("YouTube support is unavailable. Install the backend requirements.") from exc

    with tempfile.TemporaryDirectory(prefix="velox-yt-") as temp_dir:
        output_template = str(Path(temp_dir) / "source.%(ext)s")
        options = {
            "format": "bestaudio/best",
            "outtmpl": output_template,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "restrictfilenames": True,
        }
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
                audio_path = ydl.prepare_filename(info)
        except Exception as exc:
            raise PipelineError(f"Could not download audio from YouTube: {exc}") from exc

        if not os.path.exists(audio_path):
            candidates = list(Path(temp_dir).glob("source.*"))
            if not candidates:
                raise PipelineError("YouTube audio download did not produce an audio file.")
            audio_path = str(candidates[0])

        try:
            device = os.getenv("WHISPER_DEVICE", "cpu")
            compute_type = os.getenv("WHISPER_COMPUTE_TYPE", "int8" if device == "cpu" else "float16")
            model_name = os.getenv("WHISPER_MODEL", "base")
            model = _get_whisper_model(model_name, device, compute_type)
            segments, _ = model.transcribe(audio_path, vad_filter=True)
            transcript = "\n".join(segment.text.strip() for segment in segments if segment.text.strip())
        except Exception as exc:
            raise PipelineError(f"Audio transcription failed: {exc}") from exc

    if not transcript.strip():
        raise PipelineError("No speech could be transcribed from this video.")
    return transcript


def _chunk_text(text: str, max_chars: int) -> list[str]:
    """Split on paragraph/sentence boundaries where possible."""
    chunks: list[str] = []
    remaining = text.strip()
    while remaining:
        if len(remaining) <= max_chars:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, max_chars)
        if split_at < max_chars // 2:
            split_at = remaining.rfind(". ", 0, max_chars)
        if split_at < max_chars // 2:
            split_at = max_chars
        else:
            split_at += 1
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    return [chunk for chunk in chunks if chunk]


def _openrouter_completion(text: str) -> str:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise PipelineError("OPENROUTER_API_KEY is not configured in backend/.env.")
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free")
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        "temperature": 0.25,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": "Velox.ai",
    }
    try:
        response = requests.post(base_url, json=payload, headers=headers, timeout=(15, 180))
        if not response.ok:
            # Preserve provider diagnostics instead of hiding them behind requests.HTTPError.
            try:
                body = response.json()
                detail = body.get("error", {}).get("message", str(body)) if isinstance(body, dict) else str(body)
            except ValueError:
                detail = response.text
            if response.status_code in (401, 403):
                raise PipelineError("OpenRouter rejected the API key. Generate a fresh key and check backend/.env.")
            if response.status_code == 429:
                raise PipelineError("OpenRouter rate limit or free-model capacity reached. Wait or select another available model.")
            raise PipelineError(f"OpenRouter returned HTTP {response.status_code}: {str(detail)[:1200]}")
        data = response.json()
    except PipelineError:
        raise
    except requests.Timeout as exc:
        raise PipelineError("The AI provider took too long to respond. Please try again.") from exc
    except requests.RequestException as exc:
        raise PipelineError(f"Could not reach the AI provider: {exc}") from exc
    except ValueError as exc:
        raise PipelineError("The AI provider returned an invalid response.") from exc

    content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        detail = data.get("error", {}).get("message") if isinstance(data.get("error"), dict) else None
        raise PipelineError(detail or "The AI provider returned an empty summary.")
    return content.strip()


def summarize_content(input_type: str, input_source: str) -> dict:
    started = time.perf_counter()
    input_type = input_type.lower().strip()
    timings: dict[str, float] = {}

    extract_started = time.perf_counter()
    if input_type == "text":
        extracted_text = input_source.strip()
    elif input_type == "youtube":
        extracted_text = _youtube_transcript(input_source)
    else:
        raise PipelineError("Unsupported input type for text processing.")

    timings["extraction_seconds"] = round(time.perf_counter() - extract_started, 2)
    if len(extracted_text) < 20:
        raise PipelineError("There is not enough readable content to generate useful notes.")

    max_chars = int(os.getenv("VELOX_CHUNK_SIZE", "10000"))
    chunks = _chunk_text(extracted_text, max(2000, min(max_chars, 30000)))
    summary_started = time.perf_counter()
    if len(chunks) == 1:
        final_summary = _openrouter_completion(chunks[0])
    else:
        partials = []
        for index, chunk in enumerate(chunks, start=1):
            partials.append(f"Source section {index}:\n{_openrouter_completion(chunk)}")
        final_summary = _openrouter_completion(
            "Combine the following section summaries into one coherent set of study notes. "
            "Remove repetition, retain important details, and do not add unsupported facts.\n\n"
            + "\n\n".join(partials)
        )
    timings["summarization_seconds"] = round(time.perf_counter() - summary_started, 2)
    timings["total_seconds"] = round(time.perf_counter() - started, 2)
    return {
        "final_summary": final_summary,
        "extracted_text_length": len(extracted_text),
        "chunk_count": len(chunks),
        "timings": timings,
    }


def summarize_uploaded_file(path: str, input_type: str) -> dict:
    started = time.perf_counter()
    if input_type == "pdf":
        extracted_text = _extract_pdf(path)
    elif input_type == "docx":
        extracted_text = _extract_docx(path)
    else:
        raise PipelineError("Only PDF and DOCX uploads are supported.")
    extraction_seconds = round(time.perf_counter() - started, 2)

    if len(extracted_text) < 20:
        raise PipelineError("There is not enough readable content in this document to summarize.")
    max_chars = int(os.getenv("VELOX_CHUNK_SIZE", "10000"))
    chunks = _chunk_text(extracted_text, max(2000, min(max_chars, 30000)))
    summary_started = time.perf_counter()
    if len(chunks) == 1:
        final_summary = _openrouter_completion(chunks[0])
    else:
        partials = []
        for index, chunk in enumerate(chunks, start=1):
            partials.append(f"Document section {index}:\n{_openrouter_completion(chunk)}")
        final_summary = _openrouter_completion(
            "Combine these section summaries into one coherent set of study notes. "
            "Remove repetition and preserve source meaning.\n\n" + "\n\n".join(partials)
        )
    return {
        "final_summary": final_summary,
        "extracted_text_length": len(extracted_text),
        "chunk_count": len(chunks),
        "timings": {
            "extraction_seconds": extraction_seconds,
            "summarization_seconds": round(time.perf_counter() - summary_started, 2),
            "total_seconds": round(time.perf_counter() - started, 2),
        },
    }
