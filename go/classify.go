package main

import (
	"path/filepath"
	"strings"
)

type fileType int

const (
	fileTypeOther fileType = iota
	fileTypeImage
	fileTypeVideo
)

var imageExts = map[string]bool{
	".jpg": true, ".jpeg": true, ".png": true, ".tiff": true, ".tif": true,
	".bmp": true, ".gif": true, ".heic": true, ".heif": true, ".raw": true,
	".cr2": true, ".nef": true, ".arw": true, ".dng": true, ".orf": true,
	".rw2": true, ".pef": true, ".srw": true,
}

var videoExts = map[string]bool{
	".mp4": true, ".mov": true, ".avi": true, ".mkv": true, ".mts": true,
	".m2ts": true, ".wmv": true, ".flv": true, ".3gp": true, ".m4v": true,
	".mpg": true, ".mpeg": true, ".vob": true, ".ts": true,
}

func classifyFile(path string) fileType {
	ext := strings.ToLower(filepath.Ext(path))
	if imageExts[ext] {
		return fileTypeImage
	}
	if videoExts[ext] {
		return fileTypeVideo
	}
	return fileTypeOther
}
