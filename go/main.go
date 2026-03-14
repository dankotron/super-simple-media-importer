/*
Photo/Video Importer
====================
Recursively scans a source directory, classifies each file as image, video, or
other, extracts the capture date from metadata, and copies it into a
date-structured target directory (YYYY/MM/DD/).

Usage:
    importer <source_dir> <target_dir>
*/
package main

import (
	"flag"
	"fmt"
	"io"
	"log"
	"os"
	"path/filepath"
)

const videoMinBytes = 5 * 1024 * 1024 // 5 MB

type counts struct {
	total   int
	copied  int
	skipped int
	ignored int
}

func main() {
	log.SetFlags(0)

	flag.Usage = func() {
		fmt.Fprintln(os.Stderr, "Usage: importer <source_dir> <target_dir>")
		fmt.Fprintln(os.Stderr, "  Import and sort photos/videos into YYYY/MM/DD directories.")
	}
	flag.Parse()

	if flag.NArg() != 2 {
		flag.Usage()
		os.Exit(1)
	}

	sourceDir, err := filepath.Abs(flag.Arg(0))
	if err != nil {
		log.Fatalf("ERROR: %v", err)
	}
	targetDir, err := filepath.Abs(flag.Arg(1))
	if err != nil {
		log.Fatalf("ERROR: %v", err)
	}

	if err := validateDirs(sourceDir, targetDir); err != nil {
		log.Fatalf("ERROR: %v", err)
	}

	c := &counts{}

	if err := filepath.Walk(sourceDir, func(path string, info os.FileInfo, err error) error {
		if err != nil {
			log.Printf("WARNING: skipping %s: %v", path, err)
			return nil
		}
		if info.IsDir() {
			return nil
		}
		processFile(path, info, targetDir, c)
		return nil
	}); err != nil {
		log.Fatalf("ERROR: %v", err)
	}

	fmt.Println("\n--- Import Summary ---")
	fmt.Printf("  Total files found:         %d\n", c.total)
	fmt.Printf("  Copied:                    %d\n", c.copied)
	fmt.Printf("  Skipped (duplicates):      %d\n", c.skipped)
	fmt.Printf("  Ignored (other/small vid): %d\n", c.ignored)
}

func validateDirs(source, target string) error {
	for _, entry := range []struct{ label, path string }{
		{"Source", source},
		{"Target", target},
	} {
		info, err := os.Stat(entry.path)
		if err != nil {
			return fmt.Errorf("%s directory does not exist: %s", entry.label, entry.path)
		}
		if !info.IsDir() {
			return fmt.Errorf("%s path is not a directory: %s", entry.label, entry.path)
		}
	}
	return nil
}

func processFile(path string, info os.FileInfo, targetDir string, c *counts) {
	c.total++
	ft := classifyFile(path)

	if ft == fileTypeOther {
		log.Printf("INFO: Ignored (unsupported type): %s", filepath.Base(path))
		c.ignored++
		return
	}

	if ft == fileTypeVideo && info.Size() < videoMinBytes {
		log.Printf("INFO: Ignored (video < 5 MB): %s", filepath.Base(path))
		c.ignored++
		return
	}

	dt := getDate(path, ft)
	targetPath, isDuplicate := resolveTargetPath(targetDir, dt, path, info.Size())

	if isDuplicate {
		log.Printf("WARNING: Skipped duplicate: %s", path)
		c.skipped++
		return
	}

	if err := os.MkdirAll(filepath.Dir(targetPath), 0755); err != nil {
		log.Printf("WARNING: Could not create directory for %s: %v", targetPath, err)
		return
	}

	if err := copyFile(path, targetPath); err != nil {
		log.Printf("WARNING: Could not copy %s: %v", path, err)
		return
	}

	log.Printf("INFO: Copied: %s → %s", path, targetPath)
	c.copied++
}

func copyFile(src, dst string) error {
	srcFile, err := os.Open(src)
	if err != nil {
		return err
	}
	defer srcFile.Close()

	dstFile, err := os.Create(dst)
	if err != nil {
		return err
	}
	defer dstFile.Close()

	_, err = io.Copy(dstFile, srcFile)
	return err
}
