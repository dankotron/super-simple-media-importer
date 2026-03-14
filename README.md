# Photo/Video Importer

A CLI tool that recursively scans a source directory, classifies each file as image or video, extracts the capture date from metadata, and **copies** it into a date-structured target directory (`YYYY/MM/DD/`).

Two independent implementations are available:

| Flavour | Folder | README |
|---------|--------|--------|
| Go | [go/](go/) | [go/README.md](go/README.md) |
| Python | [python/](python/) | [python/README.md](python/README.md) |

## Behavior

Both implementations share identical behavior:

- **Copies** files — source is never modified
- **Filename format:** `YYYYMMDD_HHMMSS_SSS.ext` (e.g. `20240715_143022_000.jpg`)
- **No metadata?** Falls back to file modification date
- **Duplicate (same size):** skipped with a warning
- **Duplicate (different size):** kept with a counter suffix (`_1`, `_2`, …)
- **Small videos (< 5 MB):** ignored (likely thumbnails)

### Supported formats

| Type   | Extensions |
|--------|------------|
| Images | `.jpg .jpeg .png .tiff .tif .bmp .gif .heic .heif .raw .cr2 .nef .arw .dng .orf .rw2 .pef .srw` |
| Videos | `.mp4 .mov .avi .mkv .mts .m2ts .wmv .flv .3gp .m4v .mpg .mpeg .vob .ts` |

All other files are logged and skipped.

### End-of-run summary

```
--- Import Summary ---
  Total files found:         N
  Copied:                    N
  Skipped (duplicates):      N
  Ignored (other/small vid): N
```

## License

MIT License — see [LICENSE](LICENSE).
