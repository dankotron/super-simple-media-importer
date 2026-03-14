package main

import (
	"bytes"
	"encoding/binary"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// ── test helpers ──────────────────────────────────────────────────────────────

// mkBox builds a minimal MP4 box: 4-byte size + 4-byte type + content.
func mkBox(boxType string, content []byte) []byte {
	size := uint32(8 + len(content))
	buf := make([]byte, 8)
	binary.BigEndian.PutUint32(buf[:4], size)
	copy(buf[4:8], boxType)
	return append(buf, content...)
}

// mkMvhdContent builds version-0 mvhd body with the given creation_time.
func mkMvhdContent(secs uint32) []byte {
	buf := make([]byte, 8) // version(1)+flags(3)+creation_time(4)
	binary.BigEndian.PutUint32(buf[4:], secs)
	return buf
}

// ── classifyFile ─────────────────────────────────────────────────────────────

func TestClassifyFile_ImageExtensions(t *testing.T) {
	for _, ext := range []string{
		".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".gif",
		".heic", ".heif", ".raw", ".cr2", ".nef", ".arw", ".dng",
		".orf", ".rw2", ".pef", ".srw",
	} {
		if classifyFile("photo"+ext) != fileTypeImage {
			t.Errorf("expected image for %s", ext)
		}
	}
}

func TestClassifyFile_UppercaseExtension(t *testing.T) {
	if classifyFile("photo.JPG") != fileTypeImage {
		t.Error("expected image for .JPG")
	}
	if classifyFile("clip.MOV") != fileTypeVideo {
		t.Error("expected video for .MOV")
	}
}

func TestClassifyFile_VideoExtensions(t *testing.T) {
	for _, ext := range []string{
		".mp4", ".mov", ".avi", ".mkv", ".mts", ".m2ts",
		".wmv", ".flv", ".3gp", ".m4v", ".mpg", ".mpeg", ".vob", ".ts",
	} {
		if classifyFile("clip"+ext) != fileTypeVideo {
			t.Errorf("expected video for %s", ext)
		}
	}
}

func TestClassifyFile_Other(t *testing.T) {
	for _, name := range []string{"notes.txt", "doc.pdf", "README", "script.py"} {
		if classifyFile(name) != fileTypeOther {
			t.Errorf("expected other for %s", name)
		}
	}
}

// ── buildFilename ─────────────────────────────────────────────────────────────

func TestBuildFilename_NoMilliseconds(t *testing.T) {
	dt := time.Date(2024, 7, 15, 14, 30, 22, 0, time.Local)
	if got := buildFilename(dt, ".jpg"); got != "20240715_143022_000.jpg" {
		t.Errorf("got %s", got)
	}
}

func TestBuildFilename_WithMilliseconds(t *testing.T) {
	dt := time.Date(2024, 7, 15, 14, 30, 22, 123_000_000, time.Local)
	if got := buildFilename(dt, ".jpg"); got != "20240715_143022_123.jpg" {
		t.Errorf("got %s", got)
	}
}

func TestBuildFilename_ZeroPaddedMilliseconds(t *testing.T) {
	dt := time.Date(2024, 7, 15, 14, 30, 22, 5_000_000, time.Local)
	if got := buildFilename(dt, ".jpg"); got != "20240715_143022_005.jpg" {
		t.Errorf("got %s", got)
	}
}

func TestBuildFilename_ZeroPaddedDateComponents(t *testing.T) {
	dt := time.Date(2024, 3, 5, 9, 7, 3, 0, time.Local)
	if got := buildFilename(dt, ".png"); got != "20240305_090703_000.png" {
		t.Errorf("got %s", got)
	}
}

func TestBuildFilename_LowercasesExtension(t *testing.T) {
	dt := time.Date(2024, 1, 1, 0, 0, 0, 0, time.Local)
	if got := buildFilename(dt, ".MP4"); got != "20240101_000000_000.mp4" {
		t.Errorf("got %s", got)
	}
}

// ── resolveTargetPath ─────────────────────────────────────────────────────────

func TestResolveTargetPath_NoCollision(t *testing.T) {
	tmpDir := t.TempDir()
	dt := time.Date(2024, 7, 15, 14, 30, 22, 0, time.Local)

	src := filepath.Join(tmpDir, "source.jpg")
	os.WriteFile(src, bytes.Repeat([]byte("x"), 100), 0644)

	got, isDup := resolveTargetPath(tmpDir, dt, src, 100)
	if isDup {
		t.Fatal("expected no duplicate")
	}
	want := filepath.Join(tmpDir, "2024", "07", "15", "20240715_143022_000.jpg")
	if got != want {
		t.Errorf("got %s\nwant %s", got, want)
	}
}

func TestResolveTargetPath_SameSizeIsDuplicate(t *testing.T) {
	tmpDir := t.TempDir()
	dt := time.Date(2024, 7, 15, 14, 30, 22, 0, time.Local)

	dateDir := filepath.Join(tmpDir, "2024", "07", "15")
	os.MkdirAll(dateDir, 0755)
	os.WriteFile(filepath.Join(dateDir, "20240715_143022_000.jpg"), bytes.Repeat([]byte("y"), 50), 0644)

	_, isDup := resolveTargetPath(tmpDir, dt, filepath.Join(tmpDir, "src.jpg"), 50)
	if !isDup {
		t.Fatal("expected duplicate")
	}
}

func TestResolveTargetPath_DifferentSizeAppendsCounter(t *testing.T) {
	tmpDir := t.TempDir()
	dt := time.Date(2024, 7, 15, 14, 30, 22, 0, time.Local)

	dateDir := filepath.Join(tmpDir, "2024", "07", "15")
	os.MkdirAll(dateDir, 0755)
	os.WriteFile(filepath.Join(dateDir, "20240715_143022_000.jpg"), bytes.Repeat([]byte("y"), 200), 0644)

	got, isDup := resolveTargetPath(tmpDir, dt, filepath.Join(tmpDir, "src.jpg"), 100)
	if isDup {
		t.Fatal("expected no duplicate")
	}
	want := filepath.Join(tmpDir, "2024", "07", "15", "20240715_143022_000_1.jpg")
	if got != want {
		t.Errorf("got %s\nwant %s", got, want)
	}
}

func TestResolveTargetPath_CounterIncrementsMultiple(t *testing.T) {
	tmpDir := t.TempDir()
	dt := time.Date(2024, 7, 15, 14, 30, 22, 0, time.Local)

	dateDir := filepath.Join(tmpDir, "2024", "07", "15")
	os.MkdirAll(dateDir, 0755)
	os.WriteFile(filepath.Join(dateDir, "20240715_143022_000.jpg"), bytes.Repeat([]byte("a"), 200), 0644)
	os.WriteFile(filepath.Join(dateDir, "20240715_143022_000_1.jpg"), bytes.Repeat([]byte("b"), 300), 0644)

	got, isDup := resolveTargetPath(tmpDir, dt, filepath.Join(tmpDir, "src.jpg"), 100)
	if isDup {
		t.Fatal("expected no duplicate")
	}
	want := filepath.Join(tmpDir, "2024", "07", "15", "20240715_143022_000_2.jpg")
	if got != want {
		t.Errorf("got %s\nwant %s", got, want)
	}
}

func TestResolveTargetPath_SameSizeAtCounterIsDuplicate(t *testing.T) {
	tmpDir := t.TempDir()
	dt := time.Date(2024, 7, 15, 14, 30, 22, 0, time.Local)

	dateDir := filepath.Join(tmpDir, "2024", "07", "15")
	os.MkdirAll(dateDir, 0755)
	os.WriteFile(filepath.Join(dateDir, "20240715_143022_000.jpg"), bytes.Repeat([]byte("a"), 200), 0644)
	os.WriteFile(filepath.Join(dateDir, "20240715_143022_000_1.jpg"), bytes.Repeat([]byte("b"), 100), 0644)

	_, isDup := resolveTargetPath(tmpDir, dt, filepath.Join(tmpDir, "src.jpg"), 100)
	if !isDup {
		t.Fatal("expected duplicate at counter variant")
	}
}

// ── validateDirs ──────────────────────────────────────────────────────────────

func TestValidateDirs_BothValid(t *testing.T) {
	if err := validateDirs(t.TempDir(), t.TempDir()); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
}

func TestValidateDirs_MissingSource(t *testing.T) {
	src := filepath.Join(t.TempDir(), "nonexistent")
	if err := validateDirs(src, t.TempDir()); err == nil {
		t.Fatal("expected error")
	}
}

func TestValidateDirs_SourceIsFile(t *testing.T) {
	dir := t.TempDir()
	src := filepath.Join(dir, "file.txt")
	os.WriteFile(src, []byte("x"), 0644)
	if err := validateDirs(src, dir); err == nil {
		t.Fatal("expected error")
	}
}

func TestValidateDirs_MissingTarget(t *testing.T) {
	tgt := filepath.Join(t.TempDir(), "nonexistent")
	if err := validateDirs(t.TempDir(), tgt); err == nil {
		t.Fatal("expected error")
	}
}

func TestValidateDirs_TargetIsFile(t *testing.T) {
	dir := t.TempDir()
	tgt := filepath.Join(dir, "file.txt")
	os.WriteFile(tgt, []byte("x"), 0644)
	if err := validateDirs(dir, tgt); err == nil {
		t.Fatal("expected error")
	}
}

func TestValidateDirs_ErrorMentionsSource(t *testing.T) {
	src := filepath.Join(t.TempDir(), "missing_src")
	err := validateDirs(src, t.TempDir())
	if err == nil || !strings.Contains(err.Error(), "Source") {
		t.Errorf("expected error mentioning 'Source', got: %v", err)
	}
}

func TestValidateDirs_ErrorMentionsTarget(t *testing.T) {
	tgt := filepath.Join(t.TempDir(), "missing_tgt")
	err := validateDirs(t.TempDir(), tgt)
	if err == nil || !strings.Contains(err.Error(), "Target") {
		t.Errorf("expected error mentioning 'Target', got: %v", err)
	}
}

// ── scanBoxes / parseMvhd ─────────────────────────────────────────────────────

func TestScanBoxes_FindsMvhdDirectly(t *testing.T) {
	ref := time.Date(2024, 7, 15, 14, 30, 22, 0, time.UTC)
	secs := uint32(ref.Sub(mp4Epoch) / time.Second)

	data := mkBox("mvhd", mkMvhdContent(secs))
	got, ok := scanBoxes(bytes.NewReader(data), int64(len(data)))
	if !ok {
		t.Fatal("expected to find date")
	}
	if !got.UTC().Equal(ref) {
		t.Errorf("got %v, want %v", got.UTC(), ref)
	}
}

func TestScanBoxes_FindsMvhdInsideMoov(t *testing.T) {
	ref := time.Date(2024, 7, 15, 14, 30, 22, 0, time.UTC)
	secs := uint32(ref.Sub(mp4Epoch) / time.Second)

	moov := mkBox("moov", mkBox("mvhd", mkMvhdContent(secs)))
	ftyp := mkBox("ftyp", make([]byte, 4))
	data := append(ftyp, moov...)

	got, ok := scanBoxes(bytes.NewReader(data), int64(len(data)))
	if !ok {
		t.Fatal("expected to find date")
	}
	if !got.UTC().Equal(ref) {
		t.Errorf("got %v, want %v", got.UTC(), ref)
	}
}

func TestScanBoxes_NoMvhd(t *testing.T) {
	data := mkBox("ftyp", make([]byte, 8))
	_, ok := scanBoxes(bytes.NewReader(data), int64(len(data)))
	if ok {
		t.Fatal("expected no date")
	}
}

func TestScanBoxes_ZeroCreationTime(t *testing.T) {
	data := mkBox("mvhd", mkMvhdContent(0))
	_, ok := scanBoxes(bytes.NewReader(data), int64(len(data)))
	if ok {
		t.Fatal("expected no date for zero creation time")
	}
}

// ── date fallbacks ────────────────────────────────────────────────────────────

func TestGetImageDate_FallsBackToMtimeForNonExifFile(t *testing.T) {
	f, err := os.CreateTemp(t.TempDir(), "test*.jpg")
	if err != nil {
		t.Fatal(err)
	}
	f.WriteString("not a real jpeg")
	f.Close()

	mtime := fileMtime(f.Name())
	got := getImageDate(f.Name())
	if !got.Equal(mtime) {
		t.Errorf("got %v, want mtime %v", got, mtime)
	}
}

func TestGetVideoDate_FallsBackToMtimeForUnknownFormat(t *testing.T) {
	f, err := os.CreateTemp(t.TempDir(), "test*.avi")
	if err != nil {
		t.Fatal(err)
	}
	f.WriteString("not real video")
	f.Close()

	mtime := fileMtime(f.Name())
	got := getVideoDate(f.Name())
	if !got.Equal(mtime) {
		t.Errorf("got %v, want mtime %v", got, mtime)
	}
}

func TestGetVideoDate_FallsBackToMtimeForNonMp4Data(t *testing.T) {
	f, err := os.CreateTemp(t.TempDir(), "test*.mp4")
	if err != nil {
		t.Fatal(err)
	}
	f.WriteString("not real mp4")
	f.Close()

	mtime := fileMtime(f.Name())
	got := getVideoDate(f.Name())
	if !got.Equal(mtime) {
		t.Errorf("got %v, want mtime %v", got, mtime)
	}
}

func TestFileMtime_ReturnsModTime(t *testing.T) {
	f, err := os.CreateTemp(t.TempDir(), "test")
	if err != nil {
		t.Fatal(err)
	}
	f.Close()

	info, _ := os.Stat(f.Name())
	if got := fileMtime(f.Name()); !got.Equal(info.ModTime()) {
		t.Errorf("got %v, want %v", got, info.ModTime())
	}
}
