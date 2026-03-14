# Photo/Video Importer — Go

Go implementation of the [Photo/Video Importer](../README.md).

## Requirements

- Go 1.21+

## Installation

```
make tidy    # download dependencies and generate go.sum
make build   # produces ./importer (or importer.exe on Windows)
```

Or without Make:

```
go mod tidy
go build -o importer .
```

## Usage

```
./importer <source_dir> <target_dir>
```

Both directories must already exist.

## Development

```
make test
```
