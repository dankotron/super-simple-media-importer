"""Unit tests for importer.py."""

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent))

import importer
from importer import (
    VIDEO_MIN_BYTES,
    _build_filename,
    _mtime_as_datetime,
    classify_file,
    get_date,
    get_image_date,
    get_video_date,
    process_file,
    resolve_target_path,
    validate_dirs,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_image_open_mock(exif_data):
    """Return a mock suitable for patching ``Image.open`` as a context mgr."""
    mock_img = MagicMock()
    mock_img._getexif.return_value = exif_data
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_img
    mock_cm.__exit__.return_value = False
    return mock_cm


def _make_parser_mock():
    """Return a MagicMock that works as a context manager (hachoir parser)."""
    parser = MagicMock()
    parser.__enter__.return_value = parser
    parser.__exit__.return_value = False
    return parser


def _make_metadata_mock(creation_date):
    meta = MagicMock()
    meta.get.return_value = creation_date
    return meta


# ---------------------------------------------------------------------------
# classify_file
# ---------------------------------------------------------------------------


class TestClassifyFile(unittest.TestCase):

    def test_jpg_is_image(self):
        self.assertEqual(classify_file(Path("photo.jpg")), "image")

    def test_jpeg_is_image(self):
        self.assertEqual(classify_file(Path("photo.jpeg")), "image")

    def test_uppercase_extension_treated_as_image(self):
        self.assertEqual(classify_file(Path("photo.JPG")), "image")

    def test_raw_formats_are_image(self):
        for ext in (".cr2", ".nef", ".arw", ".dng", ".orf", ".rw2"):
            with self.subTest(ext=ext):
                self.assertEqual(
                    classify_file(Path(f"photo{ext}")), "image"
                )

    def test_heic_is_image(self):
        self.assertEqual(classify_file(Path("photo.heic")), "image")

    def test_png_is_image(self):
        self.assertEqual(classify_file(Path("photo.png")), "image")

    def test_mp4_is_video(self):
        self.assertEqual(classify_file(Path("clip.mp4")), "video")

    def test_mov_uppercase_is_video(self):
        self.assertEqual(classify_file(Path("clip.MOV")), "video")

    def test_common_video_formats(self):
        for ext in (".avi", ".mkv", ".mts", ".m2ts", ".wmv", ".flv"):
            with self.subTest(ext=ext):
                self.assertEqual(
                    classify_file(Path(f"clip{ext}")), "video"
                )

    def test_txt_is_other(self):
        self.assertEqual(classify_file(Path("notes.txt")), "other")

    def test_pdf_is_other(self):
        self.assertEqual(classify_file(Path("doc.pdf")), "other")

    def test_no_extension_is_other(self):
        self.assertEqual(classify_file(Path("README")), "other")

    def test_python_file_is_other(self):
        self.assertEqual(classify_file(Path("script.py")), "other")


# ---------------------------------------------------------------------------
# _mtime_as_datetime
# ---------------------------------------------------------------------------


class TestMtimeAsDatetime(unittest.TestCase):

    def test_returns_datetime_instance(self):
        with tempfile.NamedTemporaryFile() as tmp:
            result = _mtime_as_datetime(Path(tmp.name))
        self.assertIsInstance(result, datetime)

    def test_matches_os_stat_mtime(self):
        with tempfile.NamedTemporaryFile() as tmp:
            path = Path(tmp.name)
            expected = datetime.fromtimestamp(path.stat().st_mtime)
            self.assertEqual(_mtime_as_datetime(path), expected)


# ---------------------------------------------------------------------------
# get_image_date
# ---------------------------------------------------------------------------


class TestGetImageDate(unittest.TestCase):

    @patch("importer.Image.open")
    def test_uses_date_time_original(self, mock_open):
        mock_open.return_value = _make_image_open_mock(
            {36867: "2024:07:15 14:30:22"}
        )
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            result = get_image_date(Path(tmp.name))
        self.assertEqual(result, datetime(2024, 7, 15, 14, 30, 22))

    @patch("importer.Image.open")
    def test_falls_back_to_date_time_digitized(self, mock_open):
        mock_open.return_value = _make_image_open_mock(
            {36868: "2024:08:20 09:00:00"}
        )
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            result = get_image_date(Path(tmp.name))
        self.assertEqual(result, datetime(2024, 8, 20, 9, 0, 0))

    @patch("importer.Image.open")
    def test_falls_back_to_date_time_tag(self, mock_open):
        mock_open.return_value = _make_image_open_mock(
            {306: "2023:01:01 00:00:00"}
        )
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            result = get_image_date(Path(tmp.name))
        self.assertEqual(result, datetime(2023, 1, 1, 0, 0, 0))

    @patch("importer.Image.open")
    def test_prefers_date_time_original_over_others(self, mock_open):
        mock_open.return_value = _make_image_open_mock({
            36867: "2024:07:15 10:00:00",
            36868: "2024:07:16 10:00:00",
            306: "2024:07:17 10:00:00",
        })
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            result = get_image_date(Path(tmp.name))
        self.assertEqual(result, datetime(2024, 7, 15, 10, 0, 0))

    @patch("importer.Image.open")
    def test_falls_back_to_mtime_when_exif_is_none(self, mock_open):
        mock_open.return_value = _make_image_open_mock(None)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            path = Path(tmp.name)
            result = get_image_date(path)
            expected = _mtime_as_datetime(path)
        self.assertEqual(result, expected)

    @patch("importer.Image.open")
    def test_falls_back_to_mtime_on_unparseable_date(self, mock_open):
        mock_open.return_value = _make_image_open_mock(
            {36867: "not-a-valid-date"}
        )
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            path = Path(tmp.name)
            result = get_image_date(path)
            expected = _mtime_as_datetime(path)
        self.assertEqual(result, expected)

    @patch("importer.Image.open", side_effect=Exception("corrupt file"))
    def test_falls_back_to_mtime_on_open_exception(self, _):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
            path = Path(tmp.name)
            result = get_image_date(path)
            expected = _mtime_as_datetime(path)
        self.assertEqual(result, expected)


# ---------------------------------------------------------------------------
# get_video_date
# ---------------------------------------------------------------------------


class TestGetVideoDate(unittest.TestCase):

    @patch("importer.extractMetadata")
    @patch("importer.createParser")
    def test_returns_datetime_from_metadata(self, mock_cp, mock_em):
        expected = datetime(2024, 6, 10, 12, 0, 0)
        mock_cp.return_value = _make_parser_mock()
        mock_em.return_value = _make_metadata_mock(expected)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            result = get_video_date(Path(tmp.name))
        self.assertEqual(result, expected)

    @patch("importer.extractMetadata")
    @patch("importer.createParser")
    def test_parses_iso_space_string(self, mock_cp, mock_em):
        mock_cp.return_value = _make_parser_mock()
        mock_em.return_value = _make_metadata_mock("2024-06-10 12:00:00")
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            result = get_video_date(Path(tmp.name))
        self.assertEqual(result, datetime(2024, 6, 10, 12, 0, 0))

    @patch("importer.extractMetadata")
    @patch("importer.createParser")
    def test_parses_iso_t_string(self, mock_cp, mock_em):
        mock_cp.return_value = _make_parser_mock()
        mock_em.return_value = _make_metadata_mock("2024-06-10T12:00:00")
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            result = get_video_date(Path(tmp.name))
        self.assertEqual(result, datetime(2024, 6, 10, 12, 0, 0))

    @patch("importer.extractMetadata")
    @patch("importer.createParser")
    def test_falls_back_to_mtime_when_no_creation_date(
        self, mock_cp, mock_em
    ):
        mock_cp.return_value = _make_parser_mock()
        mock_em.return_value = _make_metadata_mock(None)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            path = Path(tmp.name)
            result = get_video_date(path)
            expected = _mtime_as_datetime(path)
        self.assertEqual(result, expected)

    @patch("importer.createParser", return_value=None)
    def test_falls_back_to_mtime_when_no_parser(self, _):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            path = Path(tmp.name)
            result = get_video_date(path)
            expected = _mtime_as_datetime(path)
        self.assertEqual(result, expected)

    @patch("importer.createParser", side_effect=Exception("parse error"))
    def test_falls_back_to_mtime_on_exception(self, _):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            path = Path(tmp.name)
            result = get_video_date(path)
            expected = _mtime_as_datetime(path)
        self.assertEqual(result, expected)


# ---------------------------------------------------------------------------
# get_date
# ---------------------------------------------------------------------------


class TestGetDate(unittest.TestCase):

    @patch("importer.get_image_date")
    def test_dispatches_image_to_get_image_date(self, mock_gid):
        mock_gid.return_value = datetime(2024, 1, 1)
        path = Path("photo.jpg")
        result = get_date(path, "image")
        mock_gid.assert_called_once_with(path)
        self.assertEqual(result, datetime(2024, 1, 1))

    @patch("importer.get_video_date")
    def test_dispatches_video_to_get_video_date(self, mock_gvd):
        mock_gvd.return_value = datetime(2024, 2, 2)
        path = Path("clip.mp4")
        result = get_date(path, "video")
        mock_gvd.assert_called_once_with(path)
        self.assertEqual(result, datetime(2024, 2, 2))


# ---------------------------------------------------------------------------
# _build_filename
# ---------------------------------------------------------------------------


class TestBuildFilename(unittest.TestCase):

    def test_basic_format_no_microseconds(self):
        dt = datetime(2024, 7, 15, 14, 30, 22)
        self.assertEqual(
            _build_filename(dt, ".jpg"), "20240715_143022_000.jpg"
        )

    def test_milliseconds_derived_from_microseconds(self):
        dt = datetime(2024, 7, 15, 14, 30, 22, microsecond=123456)
        self.assertEqual(
            _build_filename(dt, ".jpg"), "20240715_143022_123.jpg"
        )

    def test_milliseconds_are_zero_padded(self):
        dt = datetime(2024, 7, 15, 14, 30, 22, microsecond=5000)
        self.assertEqual(
            _build_filename(dt, ".jpg"), "20240715_143022_005.jpg"
        )

    def test_extension_is_preserved(self):
        dt = datetime(2024, 1, 1, 0, 0, 0)
        self.assertEqual(
            _build_filename(dt, ".mp4"), "20240101_000000_000.mp4"
        )

    def test_single_digit_month_and_day_zero_padded(self):
        dt = datetime(2024, 3, 5, 9, 7, 3)
        self.assertEqual(
            _build_filename(dt, ".png"), "20240305_090703_000.png"
        )


# ---------------------------------------------------------------------------
# resolve_target_path
# ---------------------------------------------------------------------------


class TestResolveTargetPath(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.target = Path(self.tmp.name)
        self.dt = datetime(2024, 7, 15, 14, 30, 22)
        self.date_folder = self.target / "2024" / "07" / "15"

    def tearDown(self):
        self.tmp.cleanup()

    def _make_source(self, suffix=".jpg", size=100):
        src_path = Path(self.tmp.name) / f"source{suffix}"
        src_path.write_bytes(b"x" * size)
        return src_path

    def test_no_collision_returns_expected_path(self):
        source = self._make_source()
        result = resolve_target_path(self.target, self.dt, source)
        self.assertEqual(
            result, self.date_folder / "20240715_143022_000.jpg"
        )

    def test_same_size_collision_returns_none(self):
        source = self._make_source(size=50)
        self.date_folder.mkdir(parents=True)
        (self.date_folder / "20240715_143022_000.jpg").write_bytes(
            b"y" * 50
        )
        result = resolve_target_path(self.target, self.dt, source)
        self.assertIsNone(result)

    def test_different_size_collision_appends_counter(self):
        source = self._make_source(size=100)
        self.date_folder.mkdir(parents=True)
        (self.date_folder / "20240715_143022_000.jpg").write_bytes(
            b"y" * 200
        )
        result = resolve_target_path(self.target, self.dt, source)
        self.assertEqual(
            result, self.date_folder / "20240715_143022_000_1.jpg"
        )

    def test_counter_increments_past_occupied_slots(self):
        source = self._make_source(size=100)
        self.date_folder.mkdir(parents=True)
        (self.date_folder / "20240715_143022_000.jpg").write_bytes(
            b"a" * 200
        )
        (self.date_folder / "20240715_143022_000_1.jpg").write_bytes(
            b"b" * 300
        )
        result = resolve_target_path(self.target, self.dt, source)
        self.assertEqual(
            result, self.date_folder / "20240715_143022_000_2.jpg"
        )

    def test_same_size_at_counter_variant_returns_none(self):
        source = self._make_source(size=100)
        self.date_folder.mkdir(parents=True)
        (self.date_folder / "20240715_143022_000.jpg").write_bytes(
            b"a" * 200
        )
        (self.date_folder / "20240715_143022_000_1.jpg").write_bytes(
            b"b" * 100  # same size as source — duplicate
        )
        result = resolve_target_path(self.target, self.dt, source)
        self.assertIsNone(result)


# ---------------------------------------------------------------------------
# process_file
# ---------------------------------------------------------------------------


class TestProcessFile(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.target = Path(self.tmp.name) / "target"
        self.target.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _counts(self):
        return {"total": 0, "copied": 0, "skipped": 0, "ignored": 0}

    def _make_file(self, suffix=".jpg", size=100):
        path = Path(self.tmp.name) / f"file{suffix}"
        path.write_bytes(b"x" * size)
        return path

    def test_other_file_increments_ignored(self):
        path = self._make_file(".txt")
        counts = self._counts()
        process_file(path, self.target, counts)
        self.assertEqual(counts["total"], 1)
        self.assertEqual(counts["ignored"], 1)
        self.assertEqual(counts["copied"], 0)

    def test_video_below_5mb_increments_ignored(self):
        path = self._make_file(".mp4", size=100)
        counts = self._counts()
        process_file(path, self.target, counts)
        self.assertEqual(counts["total"], 1)
        self.assertEqual(counts["ignored"], 1)
        self.assertEqual(counts["copied"], 0)

    @patch("importer.shutil.copy2")
    @patch(
        "importer.get_date",
        return_value=datetime(2024, 7, 15, 14, 30, 22),
    )
    def test_image_is_copied_and_counted(self, _mock_date, mock_copy):
        path = self._make_file(".jpg")
        counts = self._counts()
        process_file(path, self.target, counts)
        self.assertEqual(counts["total"], 1)
        self.assertEqual(counts["copied"], 1)
        mock_copy.assert_called_once()

    @patch("importer.shutil.copy2")
    @patch(
        "importer.get_date",
        return_value=datetime(2024, 7, 15, 14, 30, 22),
    )
    def test_large_video_is_copied_and_counted(self, _mock_date, mock_copy):
        path = self._make_file(".mp4", size=VIDEO_MIN_BYTES + 1)
        counts = self._counts()
        process_file(path, self.target, counts)
        self.assertEqual(counts["total"], 1)
        self.assertEqual(counts["copied"], 1)
        mock_copy.assert_called_once()

    @patch("importer.shutil.copy2")
    @patch("importer.resolve_target_path", return_value=None)
    @patch(
        "importer.get_date",
        return_value=datetime(2024, 7, 15, 14, 30, 22),
    )
    def test_duplicate_increments_skipped(
        self, _mock_date, _mock_rtp, mock_copy
    ):
        path = self._make_file(".jpg")
        counts = self._counts()
        process_file(path, self.target, counts)
        self.assertEqual(counts["skipped"], 1)
        self.assertEqual(counts["copied"], 0)
        mock_copy.assert_not_called()

    @patch("importer.shutil.copy2")
    @patch(
        "importer.get_date",
        return_value=datetime(2024, 7, 15, 14, 30, 22),
    )
    def test_target_date_directory_is_created(self, _mock_date, _mock_copy):
        path = self._make_file(".jpg")
        counts = self._counts()
        process_file(path, self.target, counts)
        expected_dir = self.target / "2024" / "07" / "15"
        self.assertTrue(expected_dir.is_dir())


# ---------------------------------------------------------------------------
# validate_dirs
# ---------------------------------------------------------------------------


class TestValidateDirs(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_both_valid_directories_passes(self):
        src = Path(self.tmp.name) / "src"
        tgt = Path(self.tmp.name) / "tgt"
        src.mkdir()
        tgt.mkdir()
        validate_dirs(src, tgt)  # must not raise

    def test_missing_source_raises_value_error(self):
        src = Path(self.tmp.name) / "nonexistent"
        tgt = Path(self.tmp.name)
        with self.assertRaises(ValueError):
            validate_dirs(src, tgt)

    def test_source_is_file_raises_value_error(self):
        src = Path(self.tmp.name) / "file.txt"
        src.write_text("x")
        tgt = Path(self.tmp.name)
        with self.assertRaises(ValueError):
            validate_dirs(src, tgt)

    def test_missing_target_raises_value_error(self):
        src = Path(self.tmp.name)
        tgt = Path(self.tmp.name) / "nonexistent"
        with self.assertRaises(ValueError):
            validate_dirs(src, tgt)

    def test_target_is_file_raises_value_error(self):
        src = Path(self.tmp.name)
        tgt = Path(self.tmp.name) / "file.txt"
        tgt.write_text("x")
        with self.assertRaises(ValueError):
            validate_dirs(src, tgt)

    def test_error_message_mentions_source(self):
        src = Path(self.tmp.name) / "missing_src"
        tgt = Path(self.tmp.name)
        with self.assertRaises(ValueError) as ctx:
            validate_dirs(src, tgt)
        self.assertIn("Source", str(ctx.exception))

    def test_error_message_mentions_target(self):
        src = Path(self.tmp.name)
        tgt = Path(self.tmp.name) / "missing_tgt"
        with self.assertRaises(ValueError) as ctx:
            validate_dirs(src, tgt)
        self.assertIn("Target", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
