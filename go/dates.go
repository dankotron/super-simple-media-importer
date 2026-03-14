package main

import (
	"encoding/binary"
	"io"
	"log"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/rwcarlsen/goexif/exif"
)

var mp4Epoch = time.Date(1904, 1, 1, 0, 0, 0, 0, time.UTC)

var mp4Containers = map[string]bool{
	"moov": true, "trak": true, "mdia": true, "minf": true,
}

var mp4Like = map[string]bool{
	".mp4": true, ".mov": true, ".m4v": true, ".3gp": true,
}

func getDate(path string, ft fileType) time.Time {
	if ft == fileTypeImage {
		return getImageDate(path)
	}
	return getVideoDate(path)
}

func fileMtime(path string) time.Time {
	info, err := os.Stat(path)
	if err != nil {
		return time.Now()
	}
	return info.ModTime()
}

func getImageDate(path string) time.Time {
	f, err := os.Open(path)
	if err != nil {
		log.Printf("WARNING: No EXIF date found for %s — using file modification date", filepath.Base(path))
		return fileMtime(path)
	}
	defer f.Close()

	x, err := exif.Decode(f)
	if err == nil {
		for _, tag := range []exif.FieldName{exif.DateTimeOriginal, exif.DateTimeDigitized, exif.DateTime} {
			tagVal, err := x.Get(tag)
			if err != nil {
				continue
			}
			str, err := tagVal.StringVal()
			if err != nil {
				continue
			}
			t, err := time.ParseInLocation("2006:01:02 15:04:05", str, time.Local)
			if err != nil {
				log.Printf("WARNING: Could not parse EXIF date '%s' in %s", str, path)
				continue
			}
			return t
		}
	}

	log.Printf("WARNING: No EXIF date found for %s — using file modification date", filepath.Base(path))
	return fileMtime(path)
}

func getVideoDate(path string) time.Time {
	ext := strings.ToLower(filepath.Ext(path))
	if mp4Like[ext] {
		if t, ok := parseMp4Date(path); ok {
			return t
		}
	}
	log.Printf("WARNING: No metadata date found for %s — using file modification date", filepath.Base(path))
	return fileMtime(path)
}

func parseMp4Date(path string) (time.Time, bool) {
	f, err := os.Open(path)
	if err != nil {
		return time.Time{}, false
	}
	defer f.Close()

	stat, err := f.Stat()
	if err != nil {
		return time.Time{}, false
	}
	return scanBoxes(f, stat.Size())
}

// scanBoxes recursively scans MP4/MOV boxes up to the given absolute end offset.
func scanBoxes(rs io.ReadSeeker, end int64) (time.Time, bool) {
	for {
		pos, err := rs.Seek(0, io.SeekCurrent)
		if err != nil || pos >= end {
			break
		}

		var hdr [8]byte
		if _, err := io.ReadFull(rs, hdr[:]); err != nil {
			break
		}
		rawSize := binary.BigEndian.Uint32(hdr[:4])
		boxType := string(hdr[4:8])

		var boxEnd int64
		if rawSize == 1 {
			// Extended 64-bit size
			var ext [8]byte
			if _, err := io.ReadFull(rs, ext[:]); err != nil {
				break
			}
			boxEnd = pos + int64(binary.BigEndian.Uint64(ext[:]))
		} else if rawSize == 0 {
			// Runs to end of file/scope
			boxEnd = end
		} else {
			boxEnd = pos + int64(rawSize)
		}

		if boxType == "mvhd" {
			return parseMvhd(rs)
		}

		if mp4Containers[boxType] {
			if t, ok := scanBoxes(rs, boxEnd); ok {
				return t, true
			}
		}

		if _, err := rs.Seek(boxEnd, io.SeekStart); err != nil {
			break
		}
	}
	return time.Time{}, false
}

// parseMvhd reads creation_time from the mvhd box body (reader positioned after box header).
func parseMvhd(r io.Reader) (time.Time, bool) {
	var vf [4]byte // version(1) + flags(3)
	if _, err := io.ReadFull(r, vf[:]); err != nil {
		return time.Time{}, false
	}
	version := vf[0]

	var secs uint64
	if version == 0 {
		var buf [4]byte
		if _, err := io.ReadFull(r, buf[:]); err != nil {
			return time.Time{}, false
		}
		secs = uint64(binary.BigEndian.Uint32(buf[:]))
	} else {
		var buf [8]byte
		if _, err := io.ReadFull(r, buf[:]); err != nil {
			return time.Time{}, false
		}
		secs = binary.BigEndian.Uint64(buf[:])
	}

	if secs == 0 {
		return time.Time{}, false
	}
	return mp4Epoch.Add(time.Duration(secs) * time.Second).Local(), true
}
