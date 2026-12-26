#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

try:
    from materialize_public_release_truth_packet import (
        document_release_status_lines,
        readme_release_status_line,
    )
    from public_release_authority import (
        ALLOWED_RELEASE_DECISION_STATUSES,
        CANONICAL_RELEASE_CHANNEL_SOURCE,
    )
    from public_guide_review_copy import (
        BOUND_REVIEW_README_STATUS_LINE,
        verify_review_availability,
        verify_review_snapshot_copy,
        verify_review_snapshot_section,
    )
except ModuleNotFoundError:  # Imported as scripts.verify_chummer6_docs_release_truth in tests.
    from scripts.materialize_public_release_truth_packet import (
        document_release_status_lines,
        readme_release_status_line,
    )
    from scripts.public_release_authority import (
        ALLOWED_RELEASE_DECISION_STATUSES,
        CANONICAL_RELEASE_CHANNEL_SOURCE,
    )
    from scripts.public_guide_review_copy import (
        BOUND_REVIEW_README_STATUS_LINE,
        verify_review_availability,
        verify_review_snapshot_copy,
        verify_review_snapshot_section,
    )


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_ROOT = Path(__file__).resolve().parent
PACKET_PATH = REPO_ROOT / ".guide-internal" / "receipts" / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
README_PATH = REPO_ROOT / "README.md"
STATUS_PATH = REPO_ROOT / "STATUS.md"
DOWNLOAD_PATH = REPO_ROOT / "DOWNLOAD.md"
MIGRATION_PATH = REPO_ROOT / "FROM_CHUMMER5A_TO_CHUMMER6.md"
FORBIDDEN_GITHUB_RELEASES_LINK = re.compile(r"github\.com/.*/releases", re.IGNORECASE)


def _load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _require_contains(name: str, haystack: str, needle: str) -> None:
    if needle and needle not in haystack:
        raise ValueError(f"{name} is missing required release-status line: {needle!r}")


def _verify_readme_release_status(readme: str, packet: dict[str, object], decision_status: str) -> None:
    packet_projection = readme_release_status_line(decision_status, str(packet.get("shelf_truth_line") or ""))
    # Older packets have no entry-page projection. Derive it from the same
    # checked decision and shelf facts rather than trusting an optional field.
    if "readme_status_line" in packet and packet["readme_status_line"] != packet_projection:
        raise ValueError("release truth packet README status drifted from its release decision")
    # The reviewed packet remains immutable. Its historical projection is not a
    # live availability assertion; only the bound guide gets the index referral.
    authority = packet.get("authority")
    bound_review = (
        decision_status == "review_required"
        and isinstance(authority, dict)
        and str(authority.get("releaseDecisionStatus") or "").strip() == decision_status
    )
    expected = BOUND_REVIEW_README_STATUS_LINE if bound_review else packet_projection
    _require_contains("README.md", readme, expected)
    if readme.casefold().count(expected.casefold()) != 1 or (
        bound_review and readme.splitlines().count(expected) != 1
    ):
        raise ValueError("README.md must contain one release status")
    for field in (
        "shelf_truth_line", "short_release_summary", "desktop_pick_line",
        "review_required_banner", "quality_gap_line", "architecture_scope_line",
    ):
        detail = str(packet.get(field) or "").strip()
        if detail and detail != expected and detail.casefold() in readme.casefold():
            raise ValueError(f"README.md repeats detailed release copy from {field}")
    remaining_copy = readme.replace(expected, "", 1).casefold()
    for stale_status in (
        "release review required", "release review is required", "release review is open",
        "downloads are on hold", "download handoff", "public availability claims remain paused",
        "no release shelf is claimed", "release is under review", "separately listed previews",
    ):
        if stale_status in remaining_copy:
            raise ValueError(f"README.md contains stale or repeated release status: {stale_status}")
    if any(
        marker in remaining_copy
        for marker in (
            "downloads are posted", "downloads are available", "preview downloads are visible",
            "no public downloads", "no public desktop download", "release is published", "downloads start on",
        )
    ):
        raise ValueError("README.md contains stale or repeated download availability claim")
    if FORBIDDEN_GITHUB_RELEASES_LINK.search(readme):
        raise ValueError("README.md reintroduced GitHub release acquisition wording")
    if decision_status != "stable_ready" and re.search(
        r"\b(?:gold-supported|stable-ready) release\b", remaining_copy
    ):
        raise ValueError("README.md gold-supported copy requires stable_ready authority")
    if decision_status == "review_required" and any(
        marker in remaining_copy for marker in ("downloads are available", "preview-ready release")
    ):
        raise ValueError("review-required README.md exposes an availability claim")
    if decision_status == "review_required" and re.search(
        r"https?://chummer\.run/downloads\b", readme, re.IGNORECASE
    ):
        raise ValueError("review-required README.md exposes a download handoff")
    if decision_status == "review_required":
        verify_review_availability("README.md", remaining_copy)


def _verify_review_publication_copy(
    name: str, content: str, expected_lines: tuple[str, ...],
) -> None:
    expected = {line.removeprefix("- ") for line in expected_lines}
    seen: set[str] = set()
    for raw_line in content.splitlines():
        line = re.sub(r"^[-*+]\s+", "", raw_line.strip())
        if line.casefold().startswith((
            "published:", "release status:", "candidate metadata published:",
            "candidate metadata:", "artifact review:", "public download handoff:",
            "product preview approval:",
        )) and line not in expected:
            raise ValueError(f"review-required {name} has conflicting publication status: {line!r}")
        if line in expected:
            if line in seen:
                raise ValueError(f"review-required {name} has repeated publication status: {line!r}")
            seen.add(line)


def _verify_registry_alignment(
    authority_current: Path,
    *,
    release_mode: bool,
    registry_commit: str,
    expected_release_decision_status: str,
    served_mirror: str,
) -> None:
    command = [
        "python3",
        str(SCRIPT_ROOT / "verify_public_downloads_match_registry.py"),
        "--authority-current",
        str(authority_current),
        "--registry-commit",
        registry_commit,
        "--expected-release-decision-status",
        expected_release_decision_status,
        "--served-mirror",
        served_mirror,
    ]
    if release_mode:
        command.append("--release")
    subprocess.run(
        command,
        check=True,
        stdout=subprocess.DEVNULL,
    )


def _english_join(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return f"{', '.join(items[:-1])}, and {items[-1]}"


def _download_opening(available_platforms: list[str]) -> str:
    if available_platforms:
        return f"{_english_join(available_platforms)} downloads start on `chummer.run`."
    return "Public downloads start on `chummer.run` when a release is posted."


def _review_download_opening(available_platforms: list[str]) -> str:
    if available_platforms:
        return (
            f"{_english_join(available_platforms)} artifact metadata is listed for review on "
            "`chummer.run`; download handoff is withheld."
        )
    return "No public desktop download is listed in this reviewed snapshot."


def _missing_installer_line(missing_platforms: list[str]) -> str:
    verb = "does" if len(missing_platforms) == 1 else "do"
    return f"{_english_join(missing_platforms)} {verb} not have a normal installer yet."


def _verify_document_content() -> None:
    packet = json.loads(PACKET_PATH.read_text(encoding="utf-8"))
    authority = packet.get("authority")
    if not isinstance(authority, dict):
        raise ValueError("release truth packet is missing immutable Registry authority")
    gold_copy = "\n".join(
        str(packet.get(field) or "")
        for field in ("phase_label", "quality_gap_line", "short_release_summary", "release_posture")
    ).casefold()
    authority_decision_status = str(authority.get("releaseDecisionStatus") or "").strip()
    review_required = authority_decision_status == "review_required"
    if str(packet.get("release_decision_status") or "").strip() != authority_decision_status:
        raise ValueError("release truth packet decision posture drifted from immutable Registry authority")
    if packet.get("release_posture") != authority_decision_status:
        raise ValueError("release truth packet release_posture must preserve the exact decision status")
    if (
        packet.get("release_posture") == "stable_ready" or "gold-supported" in gold_copy
    ) and authority_decision_status != "stable_ready":
        raise ValueError("gold-supported public copy requires releaseDecisionStatus=stable_ready")
    readme = _load_text(README_PATH)
    status = _load_text(STATUS_PATH)
    download = _load_text(DOWNLOAD_PATH)
    migration = _load_text(MIGRATION_PATH)
    current_status = _load_text(REPO_ROOT / "NOW" / "current-status.md")
    help_text = _load_text(REPO_ROOT / "HELP.md") if review_required else ""

    _verify_readme_release_status(readme, packet, authority_decision_status)
    if "honest pitch" not in readme or "Start here if you just want the answer" not in readme:
        raise ValueError("README.md lost the human first-answer framing")

    linux_source_build_gate = packet.get("linux_source_build_gate")
    if not isinstance(linux_source_build_gate, dict):
        raise ValueError("release truth packet is missing linux_source_build_gate")
    if str(linux_source_build_gate.get("status") or "").strip() != "passed":
        raise ValueError("linux_source_build_gate did not pass")
    if str(linux_source_build_gate.get("docker_image") or "").strip() != "debian:bookworm-slim":
        raise ValueError("linux_source_build_gate lost the expected docker image")
    if not str(linux_source_build_gate.get("rid") or "").strip().startswith("linux-"):
        raise ValueError("linux_source_build_gate lost the linux RID")
    for field_name in ("archive_sha256", "executable_sha256"):
        field_value = str(linux_source_build_gate.get(field_name) or "").strip()
        if len(field_value) != 64:
            raise ValueError(f"linux_source_build_gate has an invalid {field_name}")

    macos_source_build_contract = packet.get("macos_source_build_contract")
    if not isinstance(macos_source_build_contract, dict):
        raise ValueError("release truth packet is missing macos_source_build_contract")
    if str(macos_source_build_contract.get("status") or "").strip() != "passed":
        raise ValueError("macos_source_build_contract did not pass")
    if str(macos_source_build_contract.get("scope") or "").strip() != "script_contract_only":
        raise ValueError("macos_source_build_contract lost the bounded script-only scope")
    if str(macos_source_build_contract.get("runtime_coverage") or "").strip() != "not_run_on_non_macos_host":
        raise ValueError("macos_source_build_contract lost the bounded runtime coverage")
    if macos_source_build_contract.get("real_macos_runtime_proof_required") is not True:
        raise ValueError("macos_source_build_contract must still require real mac runtime proof")
    for field_name in (
        "maintenance_policy_marks_real_build_as_macos_only",
        "maintenance_policy_requires_two_step_install",
        "doc_marks_second_script_install",
    ):
        if macos_source_build_contract.get(field_name) is not True:
            raise ValueError(f"macos_source_build_contract lost required flag: {field_name}")

    _require_contains("STATUS.md", status, str(packet.get("shelf_truth_line") or ""))
    publication_lines = document_release_status_lines(packet, authority_decision_status)
    for name, content in (
        ("STATUS.md", status),
        ("NOW/current-status.md", current_status),
        ("DOWNLOAD.md", download),
    ):
        for line in publication_lines:
            _require_contains(name, content, line)
    missing_installer_lane_line = str(packet.get("missing_installer_lane_line") or "").strip()
    architecture_scope_line = str(packet.get("architecture_scope_line") or "").strip()
    missing_platforms = list(packet.get("missing_platforms") or [])
    if missing_platforms and missing_installer_lane_line:
        _require_contains("STATUS.md", status, missing_installer_lane_line)
    if architecture_scope_line:
        _require_contains("STATUS.md", status, architecture_scope_line)
        _require_contains("NOW/current-status.md", current_status, architecture_scope_line)

    _require_contains("NOW/current-status.md", current_status, str(packet.get("shelf_truth_line") or ""))
    _require_contains("NOW/current-status.md", current_status, str(packet.get("release_verification_summary") or ""))
    _require_contains("NOW/current-status.md", current_status, str(packet.get("known_issue_summary") or ""))

    if "Proof scope:" in download or "Claim boundary:" in download or "blanket flagship" in download:
        raise ValueError("DOWNLOAD.md reintroduced proof-scope copy")
    visible_platforms = list(packet.get("available_platforms") or packet.get("desktop_platforms_visible") or [])
    expected_download_opening = (
        _review_download_opening([str(item) for item in visible_platforms])
        if review_required
        else _download_opening([str(item) for item in visible_platforms])
    )
    if expected_download_opening not in download:
        raise ValueError("DOWNLOAD.md lost the human download opening")
    if "chummer.run" not in download:
        raise ValueError("DOWNLOAD.md lost the chummer.run download authority")
    if FORBIDDEN_GITHUB_RELEASES_LINK.search(download):
        raise ValueError("DOWNLOAD.md reintroduced GitHub release acquisition wording")
    _require_contains("DOWNLOAD.md", download, str(packet.get("shelf_truth_line") or ""))
    _require_contains("DOWNLOAD.md", download, str(packet.get("release_verification_summary") or ""))
    _require_contains("DOWNLOAD.md", download, str(packet.get("known_issue_summary") or ""))
    review_banner = str(packet.get("review_required_banner") or "").strip()
    if review_required:
        for name, content in (
            ("README.md", readme), ("STATUS.md", status), ("DOWNLOAD.md", download),
            ("FROM_CHUMMER5A_TO_CHUMMER6.md", migration), ("NOW/current-status.md", current_status),
            ("HELP.md", help_text),
        ):
            _verify_review_publication_copy(name, content, publication_lines)
            if name != "README.md":
                verify_review_snapshot_copy(name, content)
            if name in {"STATUS.md", "DOWNLOAD.md", "NOW/current-status.md"}:
                verify_review_snapshot_section(name, content, publication_lines)
        if not review_banner:
            raise ValueError("review_required release truth packet must carry an explicit review banner")
        for name, content in (
            ("DOWNLOAD.md", download),
            ("STATUS.md", status),
            ("NOW/current-status.md", current_status),
        ):
            _require_contains(name, content, review_banner)
        _require_contains(
            "FROM_CHUMMER5A_TO_CHUMMER6.md",
            migration,
            "Do not switch based on this guide yet; artifact metadata is inspectable, but download handoff remains withheld.",
        )
    for stale_phrase in (
        "Release status is missing or stale",
        "gold-ready",
        "some release notes are still catching up",
        "portable package",
        "portable builds",
        "Character math is already solid",
    ):
        combined = "\n".join([status, download, readme, migration])
        if stale_phrase.lower() in combined.lower():
            raise ValueError(f"public docs contain stale release wording: {stale_phrase}")

    if visible_platforms and not review_required:
        if len(visible_platforms) == 1:
            try_line = f"Today you can try the current builds on {visible_platforms[0]}."
        elif len(visible_platforms) == 2:
            try_line = f"Today you can try the current builds on {visible_platforms[0]} and {visible_platforms[1]}."
        else:
            try_line = f"Today you can try the current builds on {', '.join(visible_platforms[:-1])}, and {visible_platforms[-1]}."
        _require_contains("FROM_CHUMMER5A_TO_CHUMMER6.md", migration, try_line)

    if missing_platforms:
        if len(missing_platforms) == 1:
            wait_line = f"If you rely on {missing_platforms[0]} as your main platform, wait before switching full time."
        elif len(missing_platforms) == 2:
            wait_line = f"If you rely on {missing_platforms[0]} and {missing_platforms[1]} as your main platform, wait before switching full time."
        else:
            wait_line = (
                f"If you rely on {', '.join(missing_platforms[:-1])}, and {missing_platforms[-1]} as your main platform, "
                "wait before switching full time."
            )
        warning_line = _missing_installer_line([str(item) for item in missing_platforms])
        if missing_installer_lane_line != warning_line:
            raise ValueError("release truth packet missing-installer wording drifted from its platform list")
        _require_contains("FROM_CHUMMER5A_TO_CHUMMER6.md", migration, wait_line)
        _require_contains("STATUS.md", status, warning_line)



def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Chummer6 public docs against their immutable Registry release authority."
    )
    parser.add_argument(
        "--release",
        action="store_true",
        help="Mark this strict authority verification as a release workflow invocation.",
    )
    parser.add_argument(
        "--authority-current",
        type=Path,
        required=True,
        help="Explicit Registry CURRENT.json pointer; the immutable generation is derived from it.",
    )
    parser.add_argument(
        "--registry-commit",
        required=True,
        help="Exact lowercase 40-hex Registry commit bound by SNAPSHOT.json.",
    )
    parser.add_argument(
        "--expected-release-decision-status",
        choices=sorted(ALLOWED_RELEASE_DECISION_STATUSES),
        required=True,
        help="Exact decision posture required from both snapshot and receipt.",
    )
    parser.add_argument(
        "--served-mirror",
        default=CANONICAL_RELEASE_CHANNEL_SOURCE,
        help="Public served mirror URL, kept separate from immutable authority.",
    )
    args = parser.parse_args(argv)

    _verify_document_content()
    _verify_registry_alignment(
        args.authority_current,
        release_mode=args.release,
        registry_commit=args.registry_commit,
        expected_release_decision_status=args.expected_release_decision_status,
        served_mirror=args.served_mirror,
    )

    print("chummer6_docs_release_truth:ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
