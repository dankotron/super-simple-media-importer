# Design: Photo/Video Importer

## Purpose

CLI script that recursively scans a source directory, classifies each file as
image, video, or other, extracts the capture date from metadata, and **copies**
it into a date-structured target directory (`YYYY/MM/DD/`).

## Usage

```
python importer.py <source_dir> <target_dir>
```

Both directories must already exist or the script raises an error immediately.

## Dependencies

| Package  | Purpose                          |
|----------|----------------------------------|
| Pillow   | EXIF metadata extraction (images)|
| hachoir  | Metadata extraction (videos)     |

Install: `pip install -r requirements.txt`

---

## Design decisions

| Topic | Decision | Reason |
|-------|----------|--------|
| Operation | Copy (never move) | Source files are kept intact |
| Missing date metadata | Fall back to file modification date | No file is left behind |
| Filename | Timestamp-based (`YYYYMMDD_HHMMSS_SSS.ext`) | Sortable, human-readable |
| Collision — same size | Skip and log warning | Treat as duplicate |
| Collision — different size | Append counter suffix (`_1`, `_2`, …) | Both files are kept |
| Small videos (< 5 MB) | Ignore and log | Likely thumbnails or clip previews |

---

## File classification

Classification is based solely on file extension (case-insensitive).

**Images:**
`.jpg .jpeg .png .tiff .tif .bmp .gif .heic .heif .raw .cr2 .nef .arw .dng .orf .rw2 .pef .srw`

**Videos:**
`.mp4 .mov .avi .mkv .mts .m2ts .wmv .flv .3gp .m4v .mpg .mpeg .vob .ts`

Everything else is logged as ignored and skipped.

---

## Date extraction

### Images (Pillow)

EXIF tags are tried in order of preference:

1. `DateTimeOriginal` (tag 36867) — when the shutter fired
2. `DateTimeDigitized` (tag 36868) — when scanned/digitised
3. `DateTime` (tag 306) — last modification recorded by camera
4. File modification time (`os.path.getmtime`) — fallback

EXIF date string format: `"%Y:%m:%d %H:%M:%S"`

### Videos (hachoir)

1. `metadata.get('creation_date')` via `hachoir.metadata.extractMetadata`
2. File modification time (`os.path.getmtime`) — fallback

---

## Target filename format

```
YYYYMMDD_HHMMSS_SSS.ext
```

- Milliseconds are derived from `datetime.microsecond // 1000`.
- When metadata provides no sub-second precision, milliseconds are `000`.
- Example: `20240715_143022_000.jpg`

Collision naming: `20240715_143022_000_1.jpg`, `20240715_143022_000_2.jpg`, …

---

## Function map

```
importer.py
├── parse_args()             argparse: source_dir, target_dir
├── validate_dirs()          raise ValueError if either dir is missing
├── classify_file(path)      returns 'image' | 'video' | 'other'
├── get_image_date(path)     Pillow EXIF → datetime, fallback mtime
├── get_video_date(path)     hachoir metadata → datetime, fallback mtime
├── get_date(path)           dispatches to get_image_date / get_video_date
├── _build_filename(dt, ext) formats the timestamp filename
├── resolve_target_path(…)   computes destination, handles collisions
├── process_file(…)          classifies → filters → dates → copies
└── main()                   validate → walk → process → print summary
```

---

## Logging

Format: `%(levelname)s: %(message)s`

| Level   | When                                              |
|---------|---------------------------------------------------|
| INFO    | File copied (source → target)                     |
| INFO    | File ignored (unsupported type or small video)    |
| WARNING | Duplicate skipped                                 |
| WARNING | Metadata date missing, falling back to mtime      |
| WARNING | EXIF date string could not be parsed              |

---

## End-of-run summary

```
--- Import Summary ---
  Total files found:         N
  Copied:                    N
  Skipped (duplicates):      N
  Ignored (other/small vid): N
```
