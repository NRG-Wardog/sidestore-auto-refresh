"""Portable controls for the simulator screenshot evidence reader.

The reader is a standard-library PNG decoder used by the macOS simulator
preview workflow. These tests execute the same code on any host with synthetic
PNGs; they do not launch a simulator and do not claim a rendered UI.
"""

import importlib.util
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "tests/support/simulator_screenshot_evidence.py"

SPEC = importlib.util.spec_from_file_location("simulator_screenshot_evidence", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))


def pixel_rows(width, height, pixel, color_type=6):
    def packed(x, y):
        red, green, blue = pixel(x, y)
        if color_type == 0:
            return bytes([green])
        if color_type == 2:
            return bytes([red, green, blue])
        if color_type == 4:
            return bytes([green, 255])
        return bytes([red, green, blue, 255])

    return [b"".join(packed(x, y) for x in range(width)) for y in range(height)]


def _paeth(left, up, upper_left):
    estimate = left + up - upper_left
    distances = (abs(estimate - left), abs(estimate - up),
                 abs(estimate - upper_left))
    return (left, up, upper_left)[distances.index(min(distances))]


def png_from_rows(rows, color_type=6, interlace=0, filter_type=0):
    channels = MODULE.CHANNELS[color_type]
    bpp = channels
    previous = bytes(len(rows[0])) if rows else b""
    raw = b""
    for row in rows:
        encoded = bytearray()
        for i, value in enumerate(row):
            left = row[i - bpp] if i >= bpp else 0
            up = previous[i]
            upper_left = previous[i - bpp] if i >= bpp else 0
            if filter_type == 0:
                predictor = 0
            elif filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = up
            elif filter_type == 3:
                predictor = (left + up) >> 1
            else:
                predictor = _paeth(left, up, upper_left)
            encoded.append((value - predictor) & 0xFF)
        raw += bytes([filter_type]) + bytes(encoded)
        previous = row
    width = len(rows[0]) // channels if rows else 0
    header = struct.pack(">IIBBBBB", width, len(rows), 8, color_type, 0, 0, interlace)
    return (MODULE.PNG_SIGNATURE + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def rgba_png(width, height, pixel, color_type=6, interlace=0):
    return png_from_rows(pixel_rows(width, height, pixel, color_type),
                         color_type=color_type, interlace=interlace)


class ScreenshotEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    @staticmethod
    def run_cli(*arguments):
        from contextlib import redirect_stderr, redirect_stdout
        import io
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            code = MODULE.main([str(argument) for argument in arguments])
        return code, output.getvalue(), error.getvalue()

    def test_gradient_is_accepted_and_solid_screen_is_rejected(self):
        gradient = self.write("gradient.png", rgba_png(64, 96, lambda x, y: (x * 4, y * 2, 128)))
        code, output, _ = self.run_cli("check", gradient, "--min-bytes", "1",
                                      "--min-unique-colors", "16")
        self.assertEqual(code, 0, output)
        self.assertGreater(MODULE.statistics(MODULE.decode(gradient))["unique_colors"], 16)

        solid = self.write("solid.png", rgba_png(64, 96, lambda x, y: (255, 255, 255)))
        code, _, error = self.run_cli("check", solid, "--min-bytes", "1")
        self.assertEqual(code, 1)
        self.assertIn("unique", error)

    def test_screen_size_is_recorded_then_enforced(self):
        size_file = self.root / "screen-size.txt"
        first = self.write("first.png", rgba_png(80, 120, lambda x, y: (x, y, 60)))
        second = self.write("second.png", rgba_png(90, 120, lambda x, y: (x, y, 60)))
        code, _, _ = self.run_cli("check", first, "--min-bytes", "1",
                                 "--screen-size-file", size_file,
                                 "--min-unique-colors", "2")
        self.assertEqual(code, 0)
        self.assertEqual(size_file.read_text().strip(), "80x120")
        code, _, error = self.run_cli("check", second, "--min-bytes", "1",
                                      "--screen-size-file", size_file,
                                      "--min-unique-colors", "2")
        self.assertEqual(code, 1)
        self.assertIn("established", error)

    def test_identical_screenshots_do_not_change(self):
        image = self.write("same.png", rgba_png(40, 60, lambda x, y: (x, y, x + y)))
        result = MODULE.compare(MODULE.decode(image), MODULE.decode(image))
        self.assertEqual(result["changed_fraction"], 0.0)

    def test_changed_screenshots_are_measured_and_darkness_is_enforced(self):
        bright = self.write("bright.png", rgba_png(40, 60, lambda x, y: (250, 250, 250)))
        dark = self.write("dark.png", rgba_png(40, 60, lambda x, y: (5, 5, 5)))
        result = MODULE.compare(MODULE.decode(bright), MODULE.decode(dark))
        self.assertEqual(result["changed_fraction"], 1.0)

        code, _, error = self.run_cli("compare", bright, dark, "--expect-darker", "a")
        self.assertEqual(code, 1)
        self.assertIn("not darker", error)
        code, _, _ = self.run_cli("compare", bright, dark, "--expect-darker", "b",
                                 "--min-changed-fraction", "0.5")
        self.assertEqual(code, 0)

    def test_unchanged_scenario_fails_the_minimum_change_check(self):
        first = self.write("first.png", rgba_png(40, 60, lambda x, y: (x, y, 9)))
        second = self.write("second.png", rgba_png(40, 60, lambda x, y: (x, y, 9)))
        code, _, error = self.run_cli("compare", first, second,
                                      "--min-changed-fraction", "0.1")
        self.assertEqual(code, 1)
        self.assertIn("did not render", error)

    def test_compare_rejects_dimension_mismatch(self):
        first = self.write("first.png", rgba_png(40, 60, lambda x, y: (x, y, 9)))
        second = self.write("second.png", rgba_png(41, 60, lambda x, y: (x, y, 9)))
        code, _, error = self.run_cli("compare", first, second)
        self.assertEqual(code, 1)
        self.assertIn("different dimensions", error)

    def test_truncated_png_is_rejected(self):
        data = rgba_png(20, 30, lambda x, y: (x, y, 7))
        truncated = self.write("truncated.png", data[:-20])
        code, _, error = self.run_cli("stats", truncated)
        self.assertEqual(code, 1)
        self.assertIn("truncated", error)

    def test_interlaced_png_is_rejected_explicitly(self):
        interlaced = self.write("interlaced.png",
                                rgba_png(20, 30, lambda x, y: (x, y, 7), interlace=1))
        code, _, error = self.run_cli("stats", interlaced)
        self.assertEqual(code, 1)
        self.assertIn("interlaced", error)

    def test_every_png_filter_type_reconstructs_the_original_rows(self):
        rows = pixel_rows(17, 9, lambda x, y: (x * 13 + y, y * 7, 255 - x))
        for filter_type in range(5):
            with self.subTest(filter_type=filter_type):
                path = self.write(f"filter-{filter_type}.png",
                                  png_from_rows(rows, filter_type=filter_type))
                self.assertEqual(MODULE.decode(path).rows, rows)

    def test_corrupt_chunk_crc_is_rejected(self):
        data = bytearray(rgba_png(20, 30, lambda x, y: (x, y, 7)))
        data[-20] ^= 0xFF
        path = self.write("corrupt.png", bytes(data))
        code, _, error = self.run_cli("stats", path)
        self.assertEqual(code, 1)
        self.assertIn("CRC", error)

    def test_grayscale_and_rgb_inputs_are_supported(self):
        gray = self.write("gray.png",
                          rgba_png(20, 30, lambda x, y: (x, y, 7), color_type=0))
        rgb = self.write("rgb.png",
                         rgba_png(20, 30, lambda x, y: (x, y, 7), color_type=2))
        self.assertEqual(MODULE.decode(gray).channels, 1)
        self.assertEqual(MODULE.decode(rgb).channels, 3)
        self.assertGreater(MODULE.statistics(MODULE.decode(rgb))["unique_colors"], 1)


if __name__ == "__main__":
    unittest.main()
