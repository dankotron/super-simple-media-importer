# Photo/Video Importer — Python

Python implementation of the [Photo/Video Importer](../README.md).

## Requirements

- Python 3.8+
- [Pillow](https://python-pillow.org/) — image EXIF extraction
- [hachoir](https://hachoir.readthedocs.io/) — video metadata extraction

## Installation

```
pip install -r requirements.txt
```

## Usage

```
python importer.py <source_dir> <target_dir>
```

Both directories must already exist.

## Development

```
make test
```
