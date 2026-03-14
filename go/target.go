package main

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"
)

func buildFilename(dt time.Time, ext string) string {
	ms := dt.Nanosecond() / 1_000_000
	return fmt.Sprintf("%s_%03d%s", dt.Format("20060102_150405"), ms, strings.ToLower(ext))
}

// resolveTargetPath returns (targetPath, isDuplicate).
// isDuplicate=true means the source should be skipped.
func resolveTargetPath(targetDir string, dt time.Time, sourcePath string, sourceSize int64) (string, bool) {
	dateDir := filepath.Join(targetDir, dt.Format("2006"), dt.Format("01"), dt.Format("02"))
	lext := strings.ToLower(filepath.Ext(sourcePath))
	baseName := buildFilename(dt, lext)
	candidate := filepath.Join(dateDir, baseName)

	info, err := os.Stat(candidate)
	if os.IsNotExist(err) {
		return candidate, false
	}
	if err == nil && info.Size() == sourceSize {
		return "", true // exact duplicate
	}

	// Different content — find a free name with counter suffix
	stem := baseName[:len(baseName)-len(lext)]
	for i := 1; ; i++ {
		candidate = filepath.Join(dateDir, fmt.Sprintf("%s_%d%s", stem, i, lext))
		info, err = os.Stat(candidate)
		if os.IsNotExist(err) {
			return candidate, false
		}
		if err == nil && info.Size() == sourceSize {
			return "", true // duplicate at counter variant
		}
	}
}
