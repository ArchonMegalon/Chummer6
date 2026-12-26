"""Reader-side scope for historical, Registry-bound review copy."""
from __future__ import annotations

import re


BOUND_REVIEW_README_STATUS_LINE = (
    "The release is under review. See the download information "
    "for separately listed previews and their limitations."
)
REVIEW_SNAPSHOT_NOTICE = (
    "> This guide describes a reviewed snapshot. For separately listed previews and their "
    "checksums, use [official downloads](https://chummer.run/downloads). Always match the "
    "checksum to the exact build."
)
REVIEW_MACOS_ABSENCE_LINE = "There is no public macOS download in this reviewed snapshot."
BUILD_MATRIX_HEADING = re.compile(
    r"^## (?:Current build matrix|(?:Reviewed (?:candidate )?snapshot|Snapshot) build matrix)$"
)


def verify_review_availability(name: str, content: str) -> None:
    for forbidden in (
        "downloads are posted", "downloads are available", "downloads start on",
        "preview downloads are visible", "today you can try the current builds", "download now",
        "download: [open download]", "access: public download", "preview-ready release",
    ):
        if forbidden in content.casefold():
            raise ValueError(f"review-required {name} exposes an availability claim: {forbidden!r}")
    if re.search(
        r"\b(?:downloads?|previews?|installers?|builds?|packages?)\s+"
        r"(?:(?:are|is|remain|will be)\s+)?(?:(?:now|currently|publicly)\s+)*"
        r"(?:available|posted|enabled|downloadable)\b",
        content, re.IGNORECASE,
    ):
        raise ValueError(f"review-required {name} exposes an availability claim")


def verify_review_snapshot_copy(name: str, content: str) -> None:
    lines = content.splitlines()
    if lines.count(REVIEW_SNAPSHOT_NOTICE) != 1 or content.casefold().count(
        REVIEW_SNAPSHOT_NOTICE.casefold()
    ) != 1:
        raise ValueError(f"review-required {name} must contain one exact reviewed snapshot notice")
    notice_index = lines.index(REVIEW_SNAPSHOT_NOTICE)
    if notice_index >= 12 or any(line.startswith("## ") for line in lines[:notice_index]):
        raise ValueError(f"review-required {name} must show the reviewed snapshot notice early")
    fence = ""
    for line in lines[:notice_index]:
        match = re.match(r"^\s*(`{3,}|~{3,})", line)
        if match:
            marker = match.group(1)
            if not fence:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = ""
    prefix = "\n".join(lines[:notice_index])
    if fence or prefix.rfind("<!--") > prefix.rfind("-->"):
        raise ValueError(f"review-required {name} must show a visible reviewed snapshot notice")
    if re.search(r"\btoday\b", content, re.IGNORECASE):
        raise ValueError(f"review-required {name} applies today to a reviewed snapshot")
    verify_review_availability(name, content)
    if re.search(r"https?://chummer\.run/downloads/[^)\s>]|\]\(\s*/downloads/", content, re.IGNORECASE):
        raise ValueError(f"review-required {name} exposes a download handoff")


def verify_review_snapshot_section(name: str, content: str, required_lines: tuple[str, ...]) -> None:
    """Keep the preserved publication facts inside a section labelled as a snapshot."""
    expected = {line.removeprefix("- ") for line in required_lines}
    heading = ""
    for raw_line in content.splitlines():
        if raw_line.startswith("## "):
            heading = raw_line
        line = re.sub(r"^[-*+]\s+", "", raw_line.strip())
        if line in expected and not re.search(r"\bsnapshot\b", heading, re.IGNORECASE):
            raise ValueError(f"review-required {name} has candidate facts outside a snapshot section")
