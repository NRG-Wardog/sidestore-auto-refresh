#!/usr/bin/env python3
"""Validate simulator screenshots used as SSA UI evidence.

This is a portable, standard-library-only PNG reader. It exists so the
simulator preview workflow can fail closed on a screenshot that is not a valid
PNG, does not match the device screen size recorded for the run, is visually
empty, did not change when the scenario was supposed to change the UI, or was
taken while the production startup-error alert was on screen.

Commands
--------
check     Validate one screenshot and print its statistics as JSON.
stats     Print statistics for one screenshot.
scan-log  Scan a simulator runtime log for production startup-error markers.
compare   Compare two screenshots and print the changed-pixel fraction.

Nothing here launches a simulator, changes app state, or claims that an app
scenario rendered by itself; the workflow supplies the scenario and its own
log-based assertions.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}

# Keep the sample bounded so a full-resolution iPhone screenshot is cheap.
MAX_SAMPLE_COLUMNS = 400
MAX_SAMPLE_ROWS = 500

# Production startup-error markers. The embedded SideStore service is launched
# as an app extension; when that request is cancelled the app presents an alert
# whose Error ID is SS-LAUNCH-C11-L12 ("The embedded SideStore process could
# not be launched."). A screenshot taken while that alert is on screen is not a
# Home capture, even though it is a valid, non-empty PNG.
STARTUP_ALERT_PATTERNS = (
    r"SS-LAUNCH-[A-Z0-9]+(?:-[A-Z0-9]+)*",
    r"could not be launched",
    r"\[V3_SERVICE_START\] START_FAILED\b",
    r"Hiding alert\s*:\s*<SwiftUI\.PlatformAlertController",
)


class EvidenceError(Exception):
    """A screenshot cannot be used as evidence."""


class Image:
    def __init__(self, width: int, height: int, color_type: int, channels: int,
                 rows: list[bytes]) -> None:
        self.width = width
        self.height = height
        self.color_type = color_type
        self.channels = channels
        self.rows = rows


def _read_png(path: Path) -> tuple[tuple[int, ...], bytes]:
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise EvidenceError(f"{path} is not a PNG (bad signature)")
    position = len(PNG_SIGNATURE)
    header: tuple[int, ...] | None = None
    idat: list[bytes] = []
    ended = False
    while position + 8 <= len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        chunk_type = data[position + 4:position + 8]
        payload_start = position + 8
        payload_end = payload_start + length
        crc_end = payload_end + 4
        if crc_end > len(data):
            raise EvidenceError(f"{path} has a truncated {chunk_type!r} chunk")
        payload = data[payload_start:payload_end]
        recorded_crc = struct.unpack(">I", data[payload_end:crc_end])[0]
        actual_crc = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
        if recorded_crc != actual_crc:
            raise EvidenceError(f"{path} has a bad CRC for {chunk_type!r}")
        if chunk_type == b"IHDR":
            if len(payload) != 13:
                raise EvidenceError(f"{path} has a malformed IHDR")
            header = struct.unpack(">IIBBBBB", payload)
        elif chunk_type == b"IDAT":
            idat.append(payload)
        elif chunk_type == b"IEND":
            ended = True
            break
        position = crc_end
    if header is None:
        raise EvidenceError(f"{path} has no IHDR")
    if not ended:
        raise EvidenceError(f"{path} has no IEND (truncated file)")
    if not idat:
        raise EvidenceError(f"{path} has no IDAT")
    return header, b"".join(idat)


def decode(path: str | Path) -> Image:
    """Decode a non-interlaced 8-bit PNG with color type 0, 2, 4 or 6."""
    path = Path(path)
    header, compressed = _read_png(path)
    (width, height, depth, color_type, compression, filter_method,
     interlace) = header
    if width <= 0 or height <= 0:
        raise EvidenceError(f"{path} has empty dimensions {width}x{height}")
    if depth != 8:
        raise EvidenceError(f"{path} uses unsupported bit depth {depth}")
    if color_type not in CHANNELS:
        raise EvidenceError(
            f"{path} uses unsupported color type {color_type}; "
            "expected grayscale, RGB, grayscale+alpha or RGBA")
    if compression != 0 or filter_method != 0:
        raise EvidenceError(f"{path} uses unsupported PNG compression/filter method")
    if interlace != 0:
        raise EvidenceError(f"{path} is interlaced; evidence screenshots must not be")
    channels = CHANNELS[color_type]
    raw = zlib.decompress(compressed)
    stride = width * channels
    expected = (stride + 1) * height
    if len(raw) != expected:
        raise EvidenceError(
            f"{path} has {len(raw)} decoded bytes; expected {expected}")
    previous = bytearray(stride)
    rows: list[bytes] = []
    position = 0
    for y in range(height):
        filter_type = raw[position]
        position += 1
        line = bytearray(raw[position:position + stride])
        position += stride
        if filter_type == 1:  # Sub
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif filter_type == 2:  # Up
            for i in range(stride):
                line[i] = (line[i] + previous[i]) & 0xFF
        elif filter_type == 3:  # Average
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + previous[i]) >> 1)) & 0xFF
        elif filter_type == 4:  # Paeth
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                up = previous[i]
                upper_left = previous[i - channels] if i >= channels else 0
                estimate = left + up - upper_left
                distance_left = abs(estimate - left)
                distance_up = abs(estimate - up)
                distance_upper_left = abs(estimate - upper_left)
                if distance_left <= distance_up and distance_left <= distance_upper_left:
                    predictor = left
                elif distance_up <= distance_upper_left:
                    predictor = up
                else:
                    predictor = upper_left
                line[i] = (line[i] + predictor) & 0xFF
        elif filter_type != 0:
            raise EvidenceError(
                f"{path} row {y} uses unknown filter type {filter_type}")
        rows.append(bytes(line))
        previous = line
    return Image(width, height, color_type, channels, rows)


def _rgb(row: bytes, x: int, channels: int) -> tuple[int, int, int]:
    offset = x * channels
    if channels <= 2:
        value = row[offset]
        return value, value, value
    return row[offset], row[offset + 1], row[offset + 2]


def _luminance(red: int, green: int, blue: int) -> float:
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _steps(width: int, height: int) -> tuple[int, int]:
    return (max(1, width // MAX_SAMPLE_COLUMNS),
            max(1, height // MAX_SAMPLE_ROWS))


def statistics(image: Image) -> dict:
    column_step, row_step = _steps(image.width, image.height)
    colors: Counter[int] = Counter()
    count = 0
    total_luminance = 0.0
    minimum = 255.0
    maximum = 0.0
    for y in range(0, image.height, row_step):
        row = image.rows[y]
        for x in range(0, image.width, column_step):
            red, green, blue = _rgb(row, x, image.channels)
            colors[(red << 16) | (green << 8) | blue] += 1
            value = _luminance(red, green, blue)
            total_luminance += value
            minimum = min(minimum, value)
            maximum = max(maximum, value)
            count += 1
    dominant = colors.most_common(1)[0][1]
    return {
        "width": image.width,
        "height": image.height,
        "sampled_pixels": count,
        "unique_colors": len(colors),
        "nonuniform_fraction": round(1.0 - dominant / count, 6),
        "mean_luminance": round(total_luminance / count, 3),
        "min_luminance": round(minimum, 3),
        "max_luminance": round(maximum, 3),
    }


def compare(first: Image, second: Image) -> dict:
    if (first.width, first.height) != (second.width, second.height):
        raise EvidenceError(
            "screenshots have different dimensions: "
            f"{first.width}x{first.height} vs {second.width}x{second.height}")
    column_step, row_step = _steps(first.width, first.height)
    count = 0
    changed = 0
    luminance_first = 0.0
    luminance_second = 0.0
    for y in range(0, first.height, row_step):
        row_first = first.rows[y]
        row_second = second.rows[y]
        for x in range(0, first.width, column_step):
            left = _rgb(row_first, x, first.channels)
            right = _rgb(row_second, x, second.channels)
            count += 1
            if left != right:
                changed += 1
            luminance_first += _luminance(*left)
            luminance_second += _luminance(*right)
    return {
        "width": first.width,
        "height": first.height,
        "sampled_pixels": count,
        "changed_pixels": changed,
        "changed_fraction": round(changed / count, 6),
        "mean_luminance_a": round(luminance_first / count, 3),
        "mean_luminance_b": round(luminance_second / count, 3),
    }


def _runtime_text(path: str | Path, require_content: bool = True) -> str:
    path = Path(path)
    if not path.is_file():
        raise EvidenceError(f"runtime log {path} is missing")
    text = path.read_text(encoding="utf-8", errors="replace")
    if require_content and not text.strip():
        raise EvidenceError(
            f"runtime log {path} is empty; cannot rule out a startup alert")
    return text


def find_startup_alerts(text: str) -> list[tuple[int, str, str]]:
    """Return (line number, pattern, line) for production startup alerts."""
    findings: list[tuple[int, str, str]] = []
    for number, line in enumerate(text.splitlines(), 1):
        for pattern in STARTUP_ALERT_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                findings.append((number, pattern, line.strip()))
                break
    return findings


def scan_runtime_log(path: str | Path,
                     require_content: bool = True) -> list[tuple[int, str, str]]:
    """Scan a simulator runtime log for production startup-error markers."""
    return find_startup_alerts(_runtime_text(path, require_content))


def _parse_screen_size(text: str) -> tuple[int, int]:
    try:
        width, height = text.strip().lower().split("x")
        return int(width), int(height)
    except ValueError as error:
        raise EvidenceError(f"invalid screen size {text!r}; expected WIDTHxHEIGHT") from error


def check_screenshot(path: str | Path, expected_width: int | None,
                     expected_height: int | None, screen_size_file: str | None,
                     minimum_unique_colors: int,
                     minimum_nonuniform_fraction: float,
                     minimum_bytes: int,
                     minimum_width: int = 1,
                     minimum_height: int = 1,
                     runtime_log: str | None = None,
                     runtime_record: str | None = None) -> dict:
    path = Path(path)
    size = path.stat().st_size
    if size < minimum_bytes:
        raise EvidenceError(
            f"{path} is only {size} bytes; expected at least {minimum_bytes}")
    image = decode(path)
    if expected_width is not None and image.width != expected_width:
        raise EvidenceError(
            f"{path} is {image.width}px wide; expected {expected_width}")
    if expected_height is not None and image.height != expected_height:
        raise EvidenceError(
            f"{path} is {image.height}px tall; expected {expected_height}")
    if (image.height <= image.width or image.width < minimum_width
            or image.height < minimum_height):
        raise EvidenceError(
            f"{path} is {image.width}x{image.height}; expected a portrait "
            f"screenshot at least {minimum_width}x{minimum_height}")
    recorded = None
    if screen_size_file:
        size_path = Path(screen_size_file)
        if size_path.exists():
            recorded = _parse_screen_size(size_path.read_text())
            if recorded != (image.width, image.height):
                raise EvidenceError(
                    f"{path} is {image.width}x{image.height}; this run already "
                    f"established {recorded[0]}x{recorded[1]}")
        else:
            size_path.parent.mkdir(parents=True, exist_ok=True)
            size_path.write_text(f"{image.width}x{image.height}\n")
            recorded = (image.width, image.height)
    result = statistics(image)
    result["bytes"] = size
    result["recorded_screen_size"] = (
        f"{recorded[0]}x{recorded[1]}" if recorded else None)
    if result["unique_colors"] < minimum_unique_colors:
        raise EvidenceError(
            f"{path} has only {result['unique_colors']} unique sampled colors; "
            f"expected at least {minimum_unique_colors} (blank or solid screen?)")
    if result["nonuniform_fraction"] < minimum_nonuniform_fraction:
        raise EvidenceError(
            f"{path} is {result['nonuniform_fraction']:.4f} non-uniform; "
            f"expected at least {minimum_nonuniform_fraction} (visually empty?)")
    if runtime_log:
        findings = scan_runtime_log(runtime_log)
        if findings:
            if runtime_record:
                Path(runtime_record).write_text(
                    "".join(f"{number}: {line}\n"
                            for number, _, line in findings),
                    encoding="utf-8")
            raise EvidenceError(
                f"{path} captured a startup error alert: {findings[0][2]} "
                f"(runtime log {runtime_log})")
        result["runtime_log"] = str(runtime_log)
    return result


def _emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="validate one screenshot")
    check.add_argument("png")
    check.add_argument("--expected-width", type=int)
    check.add_argument("--expected-height", type=int)
    check.add_argument("--screen-size-file")
    check.add_argument("--min-unique-colors", type=int, default=16)
    check.add_argument("--min-nonuniform-fraction", type=float, default=0.01)
    check.add_argument("--min-bytes", type=int, default=10000)
    check.add_argument("--min-width", type=int, default=1)
    check.add_argument("--min-height", type=int, default=1)
    check.add_argument("--runtime-log",
                       help="simulator runtime log to scan for startup alerts")
    check.add_argument("--runtime-record",
                       help="write matched startup-alert lines here on failure")

    stats = subparsers.add_parser("stats", help="print screenshot statistics")
    stats.add_argument("png")

    scan = subparsers.add_parser("scan-log",
                                help="scan a runtime log for startup alerts")
    scan.add_argument("log")
    scan.add_argument("--record",
                      help="write matched startup-alert lines here")

    comparison = subparsers.add_parser("compare", help="compare two screenshots")
    comparison.add_argument("a")
    comparison.add_argument("b")
    comparison.add_argument("--label", default="compare")
    comparison.add_argument("--min-changed-fraction", type=float, default=0.0)
    comparison.add_argument("--expect-darker", choices=("a", "b"))
    comparison.add_argument("--min-luminance-delta", type=float, default=5.0)

    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "check":
            result = check_screenshot(
                arguments.png, arguments.expected_width,
                arguments.expected_height, arguments.screen_size_file,
                arguments.min_unique_colors,
                arguments.min_nonuniform_fraction, arguments.min_bytes,
                arguments.min_width, arguments.min_height,
                runtime_log=arguments.runtime_log,
                runtime_record=arguments.runtime_record)
            result["command"] = "check"
            result["png"] = arguments.png
            _emit(result)
            return 0
        if arguments.command == "stats":
            result = statistics(decode(arguments.png))
            result["command"] = "stats"
            result["png"] = arguments.png
            _emit(result)
            return 0
        if arguments.command == "scan-log":
            findings = scan_runtime_log(arguments.log)
            if arguments.record:
                Path(arguments.record).write_text(
                    "".join(f"{number}: {line}\n"
                            for number, _, line in findings),
                    encoding="utf-8")
            _emit({
                "command": "scan-log",
                "log": arguments.log,
                "startup_alert_matches": len(findings),
                "matches": [{"line": number, "pattern": pattern, "text": line}
                            for number, pattern, line in findings],
            })
            return 1 if findings else 0
        result = compare(decode(arguments.a), decode(arguments.b))
        result["command"] = "compare"
        result["label"] = arguments.label
        result["a"] = arguments.a
        result["b"] = arguments.b
        if result["changed_fraction"] < arguments.min_changed_fraction:
            raise EvidenceError(
                f"{arguments.label}: only {result['changed_fraction']:.4f} of "
                f"sampled pixels changed; expected at least "
                f"{arguments.min_changed_fraction} (scenario did not render?)")
        if arguments.expect_darker:
            darker = arguments.expect_darker
            first = result["mean_luminance_a"]
            second = result["mean_luminance_b"]
            actual = first if darker == "a" else second
            other = second if darker == "a" else first
            if other - actual < arguments.min_luminance_delta:
                raise EvidenceError(
                    f"{arguments.label}: screenshot {darker} is not darker by "
                    f"{arguments.min_luminance_delta} (luminance {first} vs {second})")
        _emit(result)
        return 0
    except (EvidenceError, OSError, zlib.error) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
