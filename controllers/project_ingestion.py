import logging
from typing import Any, Callable

from models.database import Database
from utils.cache_utils import get_cache, Cache
from utils.embedding_utils import embed_batch, get_embedding_function
from utils.hash_utils import hash_file, hash_text
from utils.pdf_utils import extract_text_from_pdf
from utils.project_parser import parse_project_records

logger = logging.getLogger(__name__)

TABLE_NAME = "project_knowledge_base"


def get_existing_title_hashes(
    database: Database,
    table_name: str = TABLE_NAME,
) -> set[str]:
    """Fetch all title hashes already stored in the database, with caching.

    Args:
        database: Database instance to query.
        table_name: Name of the table to query (default: project_knowledge_base).

    Returns:
        A set of existing title hash strings.
    """
    cache = get_cache()
    cache_key = f"existing_hashes:{table_name}"
    cached = cache.get(cache_key)
    if cached is not None:
        return set(cached)

    try:
        rows = database.select(table_name, columns="title_hash")
        hashes = {r.get("title_hash", "") for r in rows if r.get("title_hash")}
        cache.set(cache_key, list(hashes))
        logger.debug("Loaded %d existing title hashes from %s", len(hashes), table_name)
        return hashes
    except Exception as e:
        logger.warning("Failed to fetch existing title hashes: %s", e)
        return set()


def invalidate_hashes_cache(table_name: str = TABLE_NAME):
    """Invalidate the cached title hashes for a given table.

    Args:
        table_name: Name of the table whose hash cache should be cleared.
    """
    get_cache().set(f"existing_hashes:{table_name}", None)
    get_cache().save()


def ingest_project_pdf(
    pdf_path: str,
    department: str | None = None,
    force: bool = False,
    database: Database | None = None,
    embed_fn: Callable[[str], list[float]] | None = None,
    table_name: str = TABLE_NAME,
) -> dict[str, Any]:
    """Extract, parse, embed, and upload project records from a PDF file.

    Args:
        pdf_path: Path to the PDF file.
        department: Optional department label to assign to all records.
        force: If True, reprocess even if previously ingested.
        database: Database instance for uploads.
        embed_fn: Optional embedding function.
        table_name: Target database table name.

    Returns:
        A result dict with ingestion statistics and status.
    """
    cache = get_cache()
    if embed_fn is None:
        embed_fn = get_embedding_function()
    if database is None:
        database = Database()

    file_hash = hash_file(pdf_path)

    if not force:
        cached_file = cache.get(f"ingested_file:{file_hash}")
        if cached_file:
            logger.info("PDF already processed (hash: %s). Use force=True to reprocess.", file_hash)
            return {
                "success": True,
                "source_file": pdf_path,
                "file_hash": file_hash,
                "message": "PDF already processed. Use force=True to reprocess.",
                "from_cache": True,
            }

    text = extract_text_from_pdf(pdf_path)
    if not text or not text.strip():
        return {
            "success": False,
            "source_file": pdf_path,
            "file_hash": file_hash,
            "total_records_found": 0,
            "uploaded": 0,
            "skipped_duplicates": 0,
            "failed": 0,
            "errors": ["PDF is empty or could not be parsed"],
            "message": "PDF ingestion failed - empty file",
        }

    text_hash = hash_text(text)
    cached_records = cache.get(f"parsed_records:{text_hash}")
    if cached_records is not None and not force:
        records = cached_records
        logger.info("Using cached parsed records (%d records)", len(records))
    else:
        records = parse_project_records(
            text,
            source_file=pdf_path,
            department=department,
        )
        cache.set(f"parsed_records:{text_hash}", records)

    if not records:
        return {
            "success": False,
            "source_file": pdf_path,
            "file_hash": file_hash,
            "total_records_found": 0,
            "uploaded": 0,
            "skipped_duplicates": 0,
            "failed": 0,
            "errors": ["No project records could be parsed from the PDF"],
            "message": "PDF ingestion failed - no records found",
        }

    logger.info("Found %d project records in PDF", len(records))

    # Check for cached embeddings
    embed_cache_key = f"embedded_records:{text_hash}"
    cached_embedded = cache.get(embed_cache_key)
    if cached_embedded is not None and not force:
        records = cached_embedded
        logger.info("Using cached embeddings (%d records)", len(records))
    else:
        records = embed_batch(records, embed_fn)
        cache.set(embed_cache_key, records)

    # Deduplicate against database
    existing_hashes = get_existing_title_hashes(database, table_name)
    to_upload: list[dict] = []
    skipped = 0
    errors: list[str] = []

    for record in records:
        title_hash = record.get("title_hash", "")
        if title_hash in existing_hashes:
            skipped += 1
            continue
        to_upload.append(record)

    logger.info(
        "Records to upload: %d, skipped (duplicate): %d",
        len(to_upload),
        skipped,
    )

    if not to_upload:
        cache.set(f"ingested_file:{file_hash}", True)
        return {
            "success": True,
            "source_file": pdf_path,
            "file_hash": file_hash,
            "total_records_found": len(records),
            "uploaded": 0,
            "skipped_duplicates": skipped,
            "failed": 0,
            "errors": [],
            "message": "All records already exist in database. Nothing to upload.",
        }

    # Batch upload to Supabase
    failed_count = 0
    try:
        _batch_upload(database, table_name, to_upload)
        logger.info("Successfully uploaded %d records to %s", len(to_upload), table_name)
    except Exception as e:
        logger.error("Batch upload failed, falling back to individual inserts: %s", e)
        failed_count = _individual_upload(database, table_name, to_upload, errors)

    uploaded_count = len(to_upload) - failed_count
    cache.set(f"ingested_file:{file_hash}", True)
    invalidate_hashes_cache(table_name)
    cache.save()

    return {
        "success": failed_count == 0,
        "source_file": pdf_path,
        "file_hash": file_hash,
        "total_records_found": len(records),
        "uploaded": uploaded_count,
        "skipped_duplicates": skipped,
        "failed": failed_count,
        "errors": errors,
        "message": f"PDF ingestion completed. Uploaded {uploaded_count}, skipped {skipped}, failed {failed_count}.",
    }


def _batch_upload(
    database: Database,
    table_name: str,
    records: list[dict],
):
    """Upload a batch of records to the database in a single insert.

    Args:
        database: Database instance.
        table_name: Target table name.
        records: List of record dicts to insert.
    """
    payload = []
    for r in records:
        payload.append({
            "title": r["title"],
            "normalized_title": r.get("normalized_title", ""),
            "keywords": r.get("keywords", []),
            "department": r.get("department"),
            "source_file": r.get("source_file", ""),
            "raw_text": r.get("raw_text", ""),
            "embedding_text": r.get("embedding_text", ""),
            "title_embedding": r.get("title_embedding"),
            "keyword_embedding": r.get("keyword_embedding"),
            "combined_embedding": r.get("combined_embedding"),
            "title_hash": r.get("title_hash", ""),
        })
    database.insert(table_name, payload)


def _individual_upload(
    database: Database,
    table_name: str,
    records: list[dict],
    errors: list[str],
) -> int:
    """Insert records one at a time, collecting per-record error messages.

    Args:
        database: Database instance.
        table_name: Target table name.
        records: List of record dicts to insert.
        errors: List to which error messages are appended.

    Returns:
        The number of records that failed to insert.
    """
    failed = 0
    for r in records:
        try:
            database.insert(table_name, {
                "title": r["title"],
                "normalized_title": r.get("normalized_title", ""),
                "keywords": r.get("keywords", []),
                "department": r.get("department"),
                "source_file": r.get("source_file", ""),
                "raw_text": r.get("raw_text", ""),
                "embedding_text": r.get("embedding_text", ""),
                "title_embedding": r.get("title_embedding"),
                "keyword_embedding": r.get("keyword_embedding"),
                "combined_embedding": r.get("combined_embedding"),
                "title_hash": r.get("title_hash", ""),
            })
        except Exception as e:
            failed += 1
            err_msg = f"Failed to insert '{r.get('title', '?')}': {e}"
            errors.append(err_msg)
            logger.warning(err_msg)
    return failed
