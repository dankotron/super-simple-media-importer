"""
Photo/Video Importer
====================
Recursively scans a source directory, classifies each file as image, video, or
other, extracts the capture date from metadata, and copies it into a
date-structured target directory (YYYY/MM/DD/).

Usage:
    python importer.py <source_dir> <target_dir>
"""

import argparse
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from hachoir.metadata import extractMetadata
from hachoir.parser import createParser
from PIL import Image, UnidentifiedImageError

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".gif",
    ".heic", ".heif", ".raw", ".cr2", ".nef", ".arw", ".dng",
    ".orf", ".rw2", ".pef", ".srw",
}

VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".avi", ".mkv", ".mts", ".m2ts", ".wmv",
    ".flv", ".3gp", ".m4v", ".mpg", ".mpeg", ".vob", ".ts",
}

VIDEO_MIN_BYTES = 5 * 1024 * 1024  # 5 MB

# DateTimeOriginal, DateTimeDigitized, DateTime
EXIF_DATE_TAGS = (36867, 36868, 306)
EXIF_DATE_FORMAT = "%Y:%m:%d %H:%M:%S"

# ---------------------------------------------------------------------------
# File classification
# ---------------------------------------------------------------------------


def classify_file(path: Path) -> str:
    """Return 'image', 'video', or 'other'."""
    ext = path.suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return "image"
    if ext in VIDEO_EXTENSIONS:
        return "video"
    return "other"


# ---------------------------------------------------------------------------
# Date extraction
# ---------------------------------------------------------------------------


def _mtime_as_datetime(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime)


def get_image_date(path: Path) -> datetime:
    """Extract capture datetime from image EXIF. Falls back to mtime."""
    try:
        with Image.open(path) as img:
            exif_data = img._getexif()  # returns None for non-JPEG or no EXIF
            if exif_data:
                for tag_id in EXIF_DATE_TAGS:
                    value = exif_data.get(tag_id)
                    if value:
                        try:
                            return datetime.strptime(value, EXIF_DATE_FORMAT)
                        except ValueError:
                            logger.warning(
                                "Could not parse EXIF date '%s' in %s",
                                value,
                                path,
                            )
    except Exception:
        pass

    logger.warning(
        "No EXIF date found for %s — using file modification date",
        path.name,
    )
    return _mtime_as_datetime(path)


def get_video_date(path: Path) -> datetime:
    """Extract capture datetime from video metadata. Falls back to mtime."""
    try:
        parser = createParser(str(path))
        if parser:
            with parser:
                metadata = extractMetadata(parser)
            if metadata:
                creation_date = metadata.get("creation_date")
                if creation_date:
                    # hachoir may return a datetime or a string
                    if isinstance(creation_date, datetime):
                        return creation_date
                    # attempt string parse (ISO-like)
                    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                        try:
                            return datetime.strptime(str(creation_date), fmt)
                        except ValueError:
                            continue
    except Exception:
        pass

    logger.warning(
        "No metadata date found for %s — using file modification date",
        path.name,
    )
    return _mtime_as_datetime(path)


def get_date(path: Path, file_type: str) -> datetime:
    if file_type == "image":
        return get_image_date(path)
    return get_video_date(path)


# ---------------------------------------------------------------------------
# Target path computation
# ---------------------------------------------------------------------------


def _build_filename(dt: datetime, suffix: str) -> str:
    """Return timestamp-based filename: YYYYMMDD_HHMMSS_SSS<ext>."""
    ms = dt.microsecond // 1000
    return f"{dt.strftime('%Y%m%d_%H%M%S')}_{ms:03d}{suffix}"


def resolve_target_path(
    target_dir: Path, dt: datetime, source_path: Path
) -> Optional[Path]:
    """
    Compute destination path. If a collision occurs:
    - Same size → return None (duplicate).
    - Different size → append counter suffix until free.
    """
    date_folder = (
        target_dir / dt.strftime("%Y") / dt.strftime("%m") / dt.strftime("%d")
    )
    base_name = _build_filename(dt, source_path.suffix.lower())
    candidate = date_folder / base_name

    if not candidate.exists():
        return candidate

    source_size = source_path.stat().st_size

    # Exact duplicate check (same size)
    if candidate.stat().st_size == source_size:
        return None  # signal: duplicate

    # Different content — find a free name with counter
    stem = candidate.stem
    ext = candidate.suffix
    counter = 1
    while True:
        candidate = date_folder / f"{stem}_{counter}{ext}"
        if not candidate.exists():
            return candidate
        if candidate.stat().st_size == source_size:
            return None  # duplicate with counter variant
        counter += 1


# ---------------------------------------------------------------------------
# File processing
# ---------------------------------------------------------------------------


def process_file(path: Path, target_dir: Path, counts: dict) -> None:
    counts["total"] += 1
    file_type = classify_file(path)

    if file_type == "other":
        logger.info("Ignored (unsupported type): %s", path.name)
        counts["ignored"] += 1
        return

    if file_type == "video" and path.stat().st_size < VIDEO_MIN_BYTES:
        logger.info("Ignored (video < 5 MB): %s", path.name)
        counts["ignored"] += 1
        return

    dt = get_date(path, file_type)
    target_path = resolve_target_path(target_dir, dt, path)

    if target_path is None:
        logger.warning("Skipped duplicate: %s", path)
        counts["skipped"] += 1
        return

    target_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target_path)
    logger.info("Copied: %s → %s", path, target_path)
    counts["copied"] += 1


# ---------------------------------------------------------------------------
# Argument parsing & validation
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Import and sort photos/videos into YYYY/MM/DD directories."
        )
    )
    parser.add_argument(
        "source_dir", help="Source directory to scan recursively"
    )
    parser.add_argument("target_dir", help="Target directory for sorted files")
    return parser.parse_args()


def validate_dirs(source: Path, target: Path) -> None:
    if not source.exists():
        raise ValueError(f"Source directory does not exist: {source}")
    if not source.is_dir():
        raise ValueError(f"Source path is not a directory: {source}")
    if not target.exists():
        raise ValueError(f"Target directory does not exist: {target}")
    if not target.is_dir():
        raise ValueError(f"Target path is not a directory: {target}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    args = parse_args()
    source_dir = Path(args.source_dir).resolve()
    target_dir = Path(args.target_dir).resolve()

    validate_dirs(source_dir, target_dir)

    counts = {"total": 0, "copied": 0, "skipped": 0, "ignored": 0}

    for root, _, files in os.walk(source_dir):
        for filename in files:
            file_path = Path(root) / filename
            process_file(file_path, target_dir, counts)

    print("\n--- Import Summary ---")
    print(f"  Total files found:        {counts['total']}")
    print(f"  Copied:                   {counts['copied']}")
    print(f"  Skipped (duplicates):     {counts['skipped']}")
    print(f"  Ignored (other/small vid): {counts['ignored']}")


if __name__ == "__main__":
    main()
