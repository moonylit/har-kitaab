"""Send page pictures to Sarvam in one job and keep its raw answer on disk."""

import json
import os
import time
import urllib.request
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

SECONDS_BETWEEN_CHECKS = 5
MAX_CHECKS = 180
MAX_TRIES = 6
DEFAULT_WAIT_SECONDS = 30
DOWNLOAD_TIMEOUT_SECONDS = 60
FINISHED = {"completed", "partially_completed", "failed", "rejected"}
MIME_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
# The SDK's own retries cut Retry-After short, so we wait ourselves.
NO_SDK_RETRIES = {"max_retries": 0}


class ReadingError(RuntimeError):
    """A problem to show to the person running the test."""


class NoCredits(ReadingError):
    """Trying again does not help until credits are bought."""


class NotReached(ReadingError):
    """There is no internet, or Sarvam does not answer."""


def ask_to_pay(question: str) -> None:
    print(question)
    if input("Type yes: ").strip().lower() != "yes":
        raise ReadingError("Nothing was sent.")


def sarvam_client(env_file: Path) -> SarvamAI:
    load_dotenv(env_file)
    if not os.environ.get("SARVAM_API_KEY"):
        raise ReadingError("SARVAM_API_KEY is empty in .env.")
    return SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])


def retry_after_seconds(headers: dict[str, str] | None) -> float:
    value = {k.lower(): v for k, v in (headers or {}).items()}.get("retry-after", "")
    if value.strip().isdecimal():
        return float(value)
    try:
        wait = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
    except (TypeError, ValueError):
        return DEFAULT_WAIT_SECONDS
    return max(wait, 0)


def _not_reached(error: Exception) -> NotReached:
    # The text of the error can have a link in it, which gives access to the file.
    return NotReached(f"Sarvam could not be reached: {type(error).__name__}.")


def call[T](request: Callable[[], T]) -> T:
    for _ in range(MAX_TRIES):
        try:
            return request()
        except ApiError as error:
            if error.status_code == 402:
                raise NoCredits("The Sarvam credits are empty.") from None
            if error.status_code != 429:
                raise ReadingError(f"Sarvam gave error {error.status_code}.") from None
            time.sleep(retry_after_seconds(error.headers))
        except httpx.HTTPError as error:
            raise _not_reached(error) from None
    raise ReadingError("Sarvam is still busy. Run the script again later.")


def without_links(value):
    """Drop web links, since a download link gives access to the file."""
    if isinstance(value, dict):
        return {
            k: without_links(v)
            for k, v in value.items()
            if not (isinstance(v, str) and v.startswith(("http://", "https://")))
        }
    if isinstance(value, list):
        return [without_links(item) for item in value]
    return value


def _save(path: Path, value) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")


def load_job(raw_dir: Path) -> dict:
    path = raw_dir / "job.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def set_aside(raw_dir: Path) -> None:
    """Keep an earlier run beside the new one."""
    if raw_dir.exists():
        raw_dir.rename(raw_dir.with_name(f"raw-{time.strftime('%Y%m%d-%H%M%S')}"))


def _start(client: SarvamAI, pictures: list[Path], raw_dir: Path, language: str) -> str:
    job = load_job(raw_dir)
    if "job_id" in job:
        return job["job_id"]
    # Saved first: repeating a request with the same key never pays twice.
    job = job or {"idempotency_key": str(uuid.uuid4())}
    _save(raw_dir / "job.json", job)
    files = [(p.name, p.read_bytes(), MIME_TYPES[p.suffix.lower()]) for p in pictures]
    started = call(
        lambda: client.doc_ai.parse(
            idempotency_key=job["idempotency_key"],
            file=files,
            **({"language": language} if language else {}),
            output_format="md",
            content_type="printed",
            request_options=NO_SDK_RETRIES,
        )
    )
    _save(raw_dir / "job.json", {**job, "job_id": started.job_id})
    return started.job_id


def _wait(client: SarvamAI, job_id: str, raw_dir: Path) -> None:
    for _ in range(MAX_CHECKS):
        status = call(
            lambda: client.doc_ai.get_status(
                job_id=job_id, request_options=NO_SDK_RETRIES
            )
        ).status
        if status in ("failed", "rejected"):
            raise ReadingError(
                f"The Sarvam job {status}. To pay for a new one, rename {raw_dir}."
            )
        if status in FINISHED:
            return
        time.sleep(SECONDS_BETWEEN_CHECKS)
    raise ReadingError("The job is still running. Run the script again to continue it.")


def _download(url: str, headers: dict[str, str] | None) -> bytes:
    request = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(
            request, timeout=DOWNLOAD_TIMEOUT_SECONDS
        ) as response:
            return response.read()
    except OSError as error:
        raise _not_reached(error) from None


def read_pages(
    client: SarvamAI, pictures: list[Path], raw_dir: Path, language: str = "hi-IN"
) -> None:
    """Run or continue the job; results.json and results.zip end up in raw_dir.

    Without a language Sarvam looks for the letters of every Indian language.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    job_id = _start(client, pictures, raw_dir, language)
    _wait(client, job_id, raw_dir)
    results = call(
        lambda: client.doc_ai.get_results(
            job_id=job_id, format="json", request_options=NO_SDK_RETRIES
        )
    )
    _save(raw_dir / "results.json", without_links(results.model_dump(mode="json")))
    link = call(
        lambda: client.doc_ai.get_download_url(
            job_id=job_id, request_options=NO_SDK_RETRIES
        )
    )
    (raw_dir / "results.zip").write_bytes(_download(link.url, link.headers))


def is_complete(raw_dir: Path) -> bool:
    return all((raw_dir / name).exists() for name in ("results.json", "results.zip"))


def _box(block: dict, page: dict) -> list[float] | None:
    """Where the block stands: left, top, right and bottom, each from 0 to 1."""
    if box := block.get("bbox_norm"):
        return box
    corners = block.get("coordinates") or {}
    width, height = page.get("image_width"), page.get("image_height")
    values = [corners.get(name) for name in ("x1", "y1", "x2", "y2")]
    if not width or not height or None in values:
        return None
    return [v / size for v, size in zip(values, (width, height) * 2, strict=True)]


def page_blocks(raw_dir: Path) -> dict[str, list[dict]]:
    """Blocks of each picture in reading order, by name without the extension."""
    results = json.loads((raw_dir / "results.json").read_text(encoding="utf-8"))
    pages = {}
    for document in results["documents"]:
        blocks = [
            {**block, "bbox_norm": _box(block, page)}
            for page in document.get("pages") or []
            for block in page.get("blocks") or []
        ]
        ordered = sorted(blocks, key=lambda block: block.get("reading_order") or 0)
        pages[Path(document["filename"]).stem] = ordered
    return pages


def page_texts(raw_dir: Path) -> dict[str, str]:
    return {
        name: "\n".join(block.get("text") or "" for block in blocks)
        for name, blocks in page_blocks(raw_dir).items()
    }
