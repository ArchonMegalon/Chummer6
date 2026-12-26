#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch


SCRIPT_PATH = Path(__file__).resolve().parent / "verify_chummer6_docs_release_truth.py"
SPEC = importlib.util.spec_from_file_location("verify_chummer6_docs_release_truth_module", SCRIPT_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

FIRST_IMPRESSION_SPEC = importlib.util.spec_from_file_location(
    "verify_public_guide_first_impression_module",
    SCRIPT_PATH.with_name("verify_public_guide_first_impression.py"),
)
assert FIRST_IMPRESSION_SPEC and FIRST_IMPRESSION_SPEC.loader
FIRST_IMPRESSION = importlib.util.module_from_spec(FIRST_IMPRESSION_SPEC)
FIRST_IMPRESSION_SPEC.loader.exec_module(FIRST_IMPRESSION)

BOUND_REVIEW_README_LINE = (
    "The release is under review. See the download information "
    "for separately listed previews and their limitations."
)
SNAPSHOT_NOTICE = (
    "> This guide describes a reviewed snapshot. For separately listed previews and their "
    "checksums, use [official downloads](https://chummer.run/downloads). Always match the "
    "checksum to the exact build."
)
REVIEW_PAGES = (
    "DOWNLOAD.md", "STATUS.md", "NOW/current-status.md", "HELP.md", "FROM_CHUMMER5A_TO_CHUMMER6.md",
)


class DocsReleaseTruthVerifierTests(unittest.TestCase):
    def test_missing_installer_line_uses_list_grammar_without_pluralizing_the_object(self) -> None:
        self.assertEqual(
            "Linux and macOS do not have a normal installer yet.",
            MODULE._missing_installer_line(["Linux", "macOS"]),
        )

    def _write_fixture(
        self,
        root: Path,
        *,
        shelf_truth_line: str,
        available_platforms: list[str],
        missing_platforms: list[str],
        missing_installer_lane_line: str,
        architecture_scope_line: str,
        download_warning_line: str,
        migration_preview_line: str,
        migration_wait_line: str | None = None,
        decision_status: str = "preview_ready",
        review_banner: str = "",
    ) -> None:
        packet = {
            "authority": {"releaseDecisionStatus": decision_status},
            "authority_binding_status": "bound",
            "release_decision_status": decision_status,
            "release_posture": decision_status,
            "shelf_truth_line": shelf_truth_line,
            "short_release_summary": (
                "Release review is required. Inspect the recorded artifact metadata, but do not "
                "rely on a download route until public delivery converges."
                if decision_status == "review_required"
                else "Use the files linked on [Download](DOWNLOAD.md). If your platform is not listed there yet, wait before switching full time."
            ),
            "desktop_pick_line": "If you see both desktop apps, start with Avalonia.",
            "published_line": "Published: June 21, 2026 at 5:53 UTC.",
            "published_at": "June 21, 2026 at 5:53 UTC",
            "release_status": "Published",
            "release_status_slug": "published",
            "release_verification_summary": "This release covers installs and recovery.",
            "known_issue_summary": "No current download blocker is listed for these installers.",
            "linux_source_build_gate": {
                "status": "passed",
                "generated_at_utc": "20260622T201728Z",
                "docker_image": "debian:bookworm-slim",
                "rid": "linux-x64",
                "archive_sha256": "c045d341fd0a64b862e1546db188c5fd4ebb728fac0521133908e7724ecf44d7",
                "executable_sha256": "0744cbfbaac51ceeed13aaa376224000a50f984cf52cb7ee036d1670e343f786",
            },
            "macos_source_build_contract": {
                "status": "passed",
                "generated_at_utc": "2026-06-27T20:59:24Z",
                "scope": "script_contract_only",
                "runtime_coverage": "not_run_on_non_macos_host",
                "real_macos_runtime_proof_required": True,
                "maintenance_policy_marks_real_build_as_macos_only": True,
                "maintenance_policy_requires_two_step_install": True,
                "doc_marks_second_script_install": True,
            },
            "available_platforms": available_platforms,
            "missing_platforms": missing_platforms,
            "missing_installer_lane_line": missing_installer_lane_line,
            "architecture_scope_line": architecture_scope_line,
            "review_required_banner": review_banner,
            "readme_status_line": MODULE.readme_release_status_line(decision_status, shelf_truth_line),
        }
        (root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json").write_text(
            json.dumps(packet, indent=2) + "\n",
            encoding="utf-8",
        )
        (root / "README.md").write_text(
            "\n".join(
                [
                    "# Chummer6",
                    "Build a Shadowrun runner.",
                    "If you are here to decide whether this is worth your time, the honest pitch is simple.",
                    "## Start here if you just want the answer",
                    BOUND_REVIEW_README_LINE if decision_status == "review_required" else packet["readme_status_line"],
                    "[Download information](DOWNLOAD.md)",
                    "[Status](STATUS.md)",
                    "[From Chummer5a to Chummer6](FROM_CHUMMER5A_TO_CHUMMER6.md)",
                    "[Campaign tools](HORIZONS/README.md)",
                ]
            ),
            encoding="utf-8",
        )
        publication_rows = (
            [
                "- Candidate metadata published: June 21, 2026 at 5:53 UTC.",
                "- Candidate metadata: Published.",
                "- Artifact review: Under review.",
                "- Public download handoff: Withheld.",
                "- Product preview approval: Not granted.",
            ]
            if decision_status == "review_required"
            else [packet["published_line"], f"- Release status: {packet['release_status']}."]
        )
        snapshot_rows = (
            [SNAPSHOT_NOTICE, "## Reviewed candidate snapshot"]
            if decision_status == "review_required" else []
        )
        (root / "STATUS.md").write_text(
            "\n".join(
                [
                    "# Status",
                    *snapshot_rows,
                    *([review_banner] if review_banner else []),
                    *publication_rows,
                    packet["shelf_truth_line"],
                    packet["architecture_scope_line"],
                    packet["missing_installer_lane_line"],
                ]
            ),
            encoding="utf-8",
        )
        (root / "DOWNLOAD.md").write_text(
            "\n".join(
                [
                    "# Download",
                    *snapshot_rows,
                    *([review_banner] if review_banner else []),
                    (
                        MODULE._review_download_opening(available_platforms)
                        if decision_status == "review_required"
                        else MODULE._download_opening(available_platforms)
                    ),
                    *publication_rows,
                    packet["shelf_truth_line"],
                    "Downloads are served from chummer.run.",
                    packet["release_verification_summary"],
                    packet["known_issue_summary"],
                    download_warning_line,
                ]
            ),
            encoding="utf-8",
        )
        now_dir = root / "NOW"
        now_dir.mkdir(parents=True, exist_ok=True)
        (now_dir / "current-status.md").write_text(
            "\n".join(
                [
                    "# Current status",
                    *snapshot_rows,
                    *([review_banner] if review_banner else []),
                    *publication_rows,
                    packet["shelf_truth_line"],
                    packet["architecture_scope_line"],
                    packet["release_verification_summary"],
                    packet["known_issue_summary"],
                ]
            ),
            encoding="utf-8",
        )
        migration_rows = [
            "# From Chummer5a to Chummer6",
            *snapshot_rows,
            migration_preview_line,
        ]
        if migration_wait_line:
            migration_rows.append(migration_wait_line)
        (root / "FROM_CHUMMER5A_TO_CHUMMER6.md").write_text("\n".join(migration_rows), encoding="utf-8")
        (root / "HELP.md").write_text("\n".join(["# Help", *snapshot_rows]), encoding="utf-8")

    def _write_entry_fixture(self, root: Path, decision_status: str) -> None:
        review_required = decision_status == "review_required"
        self._write_fixture(
            root,
            shelf_truth_line=(
                "Windows and Linux artifact metadata is listed for review; download handoff is withheld."
                if review_required else "Windows and Linux downloads are posted."
            ),
            available_platforms=["Windows", "Linux"],
            missing_platforms=[],
            missing_installer_lane_line=(
                "Desktop artifact metadata is recorded for the listed platforms."
                if review_required else "Normal installers are available on every promised desktop platform."
            ),
            architecture_scope_line="Desktop artifact metadata is recorded for Windows and Linux.",
            download_warning_line="Check the download information before switching.",
            migration_preview_line=(
                "Do not switch based on this guide yet; artifact metadata is inspectable, "
                "but download handoff remains withheld."
                if review_required else "Today you can try the current builds on Windows and Linux."
            ),
            decision_status=decision_status,
            review_banner="Release review required." if review_required else "",
        )

    def _verify_entry_fixture(self, root: Path) -> None:
        with patch.multiple(
            MODULE,
            REPO_ROOT=root,
            PACKET_PATH=root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json",
            README_PATH=root / "README.md",
            STATUS_PATH=root / "STATUS.md",
            DOWNLOAD_PATH=root / "DOWNLOAD.md",
            MIGRATION_PATH=root / "FROM_CHUMMER5A_TO_CHUMMER6.md",
        ):
            MODULE._verify_document_content()

    def test_concise_readme_accepts_bound_review_preview_and_stable_states(self) -> None:
        for decision in ("review_required", "preview_ready", "stable_ready"):
            with self.subTest(decision=decision), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._write_entry_fixture(root, decision)
                self._verify_entry_fixture(root)
                readme = (root / "README.md").read_text(encoding="utf-8")
                self.assertEqual(FIRST_IMPRESSION._readme_failures(readme), [])
                # The concise copy also works with packets predating the new field.
                packet_path = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                packet = json.loads(packet_path.read_text(encoding="utf-8"))
                packet.pop("readme_status_line")
                packet_path.write_text(json.dumps(packet), encoding="utf-8")
                self._verify_entry_fixture(root)

    def test_readme_rejects_duplicate_status_and_old_detailed_release_blocks(self) -> None:
        for decision in ("review_required", "preview_ready", "stable_ready"):
            for field in ("readme_status_line", "short_release_summary", "desktop_pick_line"):
                with self.subTest(decision=decision, field=field), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._write_entry_fixture(root, decision)
                    packet = json.loads(
                        (root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json").read_text(encoding="utf-8")
                    )
                    readme_path = root / "README.md"
                    readme_path.write_text(
                        readme_path.read_text(encoding="utf-8") + "\n" + (
                            BOUND_REVIEW_README_LINE
                            if decision == "review_required" and field == "readme_status_line" else packet[field]
                        ), encoding="utf-8"
                    )
                    with self.assertRaisesRegex(ValueError, "one release status|repeats detailed release copy"):
                        self._verify_entry_fixture(root)

    def test_available_readme_rejects_stale_withheld_or_wrong_platform_status(self) -> None:
        for decision in ("preview_ready", "stable_ready"):
            for stale_copy in (
                "Public downloads are on hold while release review is open.",
                "Today: Release review required.",
                "Windows artifact metadata is listed for review; download handoff is withheld.",
                "Windows downloads are posted.",
            ):
                with self.subTest(decision=decision, copy=stale_copy), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._write_entry_fixture(root, decision)
                    readme_path = root / "README.md"
                    original = readme_path.read_text(encoding="utf-8")
                    readme_path.write_text(original + "\n" + stale_copy, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "stale or repeated|missing required"):
                        self._verify_entry_fixture(root)
                    readme_path.write_text(
                        original.replace("Windows and Linux downloads are posted.", stale_copy), encoding="utf-8"
                    )
                    with self.assertRaisesRegex(ValueError, "missing required"):
                        self._verify_entry_fixture(root)

    def test_readme_projection_cannot_override_the_release_decision(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_entry_fixture(root, "review_required")
            packet_path = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            packet["readme_status_line"] = "Windows and Linux downloads are posted."
            packet_path.write_text(json.dumps(packet), encoding="utf-8")
            readme_path = root / "README.md"
            readme_path.write_text(
                readme_path.read_text(encoding="utf-8").replace(
                    BOUND_REVIEW_README_LINE, packet["readme_status_line"]
                ), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "README status drifted"):
                self._verify_entry_fixture(root)

    def test_review_readme_rejects_unsupported_availability_and_download_handoffs(self) -> None:
        for extra in (
            "Windows and Linux downloads are available.",
            "Windows and Linux downloads are posted.",
            "Preview downloads are visible for Windows.",
            "No public downloads are posted right now.",
            "Windows installers are now available.",
            "Today you can try the current builds on Windows.",
            "[Download now](https://chummer.run/downloads)",
            "https://chummer.run/downloads/install/another-build",
            "[Builds](https://github.com/ArchonMegalon/chummer6-ui/releases)",
            "Gold-supported release",
        ):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._write_entry_fixture(root, "review_required")
                readme_path = root / "README.md"
                readme_path.write_text(readme_path.read_text(encoding="utf-8") + "\n" + extra, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "availability claim|download handoff|acquisition|stable_ready"):
                    self._verify_entry_fixture(root)

    def test_preview_readme_cannot_append_a_gold_supported_claim(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_entry_fixture(root, "preview_ready")
            readme_path = root / "README.md"
            readme_path.write_text(
                readme_path.read_text(encoding="utf-8") + "\nGold-supported release", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "stable_ready"):
                self._verify_entry_fixture(root)

    def test_bound_review_readme_requires_the_exact_new_line(self) -> None:
        for replacement in (
            "",
            "Public downloads are on hold while release review is open.",
            BOUND_REVIEW_README_LINE.replace("limitations", "availability"),
            "The release is under review.",
        ):
            with self.subTest(copy=replacement), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._write_entry_fixture(root, "review_required")
                readme = root / "README.md"
                readme.write_text(
                    readme.read_text(encoding="utf-8").replace(BOUND_REVIEW_README_LINE, replacement),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "missing required"):
                    self._verify_entry_fixture(root)

    def test_bound_referral_does_not_change_the_unbound_readme_state(self) -> None:
        legacy = "Public downloads are on hold while release review is open."
        packet = {
            "authority_binding_status": "unbound_review_placeholder",
            "readme_status_line": legacy,
        }
        MODULE._verify_readme_release_status(legacy, packet, "review_required")
        with self.assertRaisesRegex(ValueError, "missing required"):
            MODULE._verify_readme_release_status(BOUND_REVIEW_README_LINE, packet, "review_required")

    def test_placeholder_label_cannot_override_bound_review_readme_copy(self) -> None:
        packet = {
            "authority": {"releaseDecisionStatus": "review_required"},
            "authority_binding_status": "unbound_review_placeholder",
        }
        with self.assertRaisesRegex(ValueError, "missing required"):
            MODULE._verify_readme_release_status(
                "Public downloads are on hold while release review is open.", packet, "review_required",
            )

    def test_review_pages_require_one_early_exact_snapshot_notice(self) -> None:
        for relative in REVIEW_PAGES:
            for mutation in (
                "absent", "duplicate", "case_duplicate", "changed", "late", "after_section", "code", "comment",
            ):
                with self.subTest(page=relative, mutation=mutation), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._write_entry_fixture(root, "review_required")
                    path = root / relative
                    content = path.read_text(encoding="utf-8")
                    replacement = {
                        "absent": "",
                        "duplicate": SNAPSHOT_NOTICE + "\n" + SNAPSHOT_NOTICE,
                        "case_duplicate": SNAPSHOT_NOTICE + "\n" + SNAPSHOT_NOTICE.upper(),
                        "changed": SNAPSHOT_NOTICE.replace("the exact build", "any build"),
                        "late": "\n" * 12 + SNAPSHOT_NOTICE,
                        "after_section": "## Details\n" + SNAPSHOT_NOTICE,
                        "code": "```text\n" + SNAPSHOT_NOTICE + "\n```",
                        "comment": "<!--\n" + SNAPSHOT_NOTICE + "\n-->",
                    }[mutation]
                    path.write_text(content.replace(SNAPSHOT_NOTICE, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "snapshot notice"):
                        self._verify_entry_fixture(root)

    def test_review_candidate_facts_require_snapshot_sections(self) -> None:
        for relative in ("DOWNLOAD.md", "STATUS.md", "NOW/current-status.md"):
            with self.subTest(page=relative), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._write_entry_fixture(root, "review_required")
                path = root / relative
                path.write_text(
                    path.read_text(encoding="utf-8").replace("## Reviewed candidate snapshot", "## Release review"),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "outside a snapshot section"):
                    self._verify_entry_fixture(root)

    def test_review_pages_reject_current_availability_and_today_copy(self) -> None:
        for relative in REVIEW_PAGES:
            for extra in (
                "## Today",
                "There is no public macOS download today.",
                "Windows downloads are now available.",
                "Preview downloads are visible for Windows.",
                "[Installer](https://chummer.run/downloads/install/another-build)",
                "https://chummer.run/downloads/install/another-build",
            ):
                with self.subTest(page=relative, copy=extra), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._write_entry_fixture(root, "review_required")
                    path = root / relative
                    path.write_text(path.read_text(encoding="utf-8") + "\n" + extra, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "today|availability claim|download handoff"):
                        self._verify_entry_fixture(root)

    def test_review_docs_reject_repeated_candidate_facts(self) -> None:
        for relative in ("DOWNLOAD.md", "STATUS.md", "NOW/current-status.md"):
            with self.subTest(page=relative), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._write_entry_fixture(root, "review_required")
                path = root / relative
                path.write_text(
                    path.read_text(encoding="utf-8") + "\n- Public download handoff: Withheld.",
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "repeated publication status"):
                    self._verify_entry_fixture(root)

    def test_first_impression_rejects_duplicate_download_and_migration_routes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_entry_fixture(root, "review_required")
            readme = (root / "README.md").read_text(encoding="utf-8")
            for duplicate, target in (
                ("[Download builds](DOWNLOAD.md)", "DOWNLOAD.md"),
                ("[Download](./DOWNLOAD.md#installers)", "DOWNLOAD.md"),
                ("[Moving from Chummer5a](FROM_CHUMMER5A_TO_CHUMMER6.md)", "FROM_CHUMMER5A_TO_CHUMMER6.md"),
            ):
                with self.subTest(duplicate=duplicate):
                    self.assertIn(
                        f"README.md must have one link to {target}",
                        FIRST_IMPRESSION._readme_failures(readme + "\n" + duplicate),
                    )
            self.assertTrue(FIRST_IMPRESSION._readme_failures(readme.replace("[Download information]", "[Download]")))

    def test_checked_in_readme_keeps_the_human_opening_and_issue_destination(self) -> None:
        readme = (SCRIPT_PATH.parents[1] / "README.md").read_text(encoding="utf-8")
        self.assertEqual(FIRST_IMPRESSION._readme_failures(readme), [])
        self.assertIn("https://github.com/ArchonMegalon/chummer6-ui/issues", readme)
        self.assertIn("see why the numbers changed, and keep game night moving", readme)

    def _write_review_fixture(self, root: Path) -> dict[str, object]:
        self._write_entry_fixture(root, "review_required")
        packet_path = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        self.assertEqual(packet["authority"]["releaseDecisionStatus"], "review_required")
        return packet

    def test_checked_in_public_guide_matches_release_truth_packet(self) -> None:
        MODULE._verify_document_content()

    def test_review_docs_reject_false_publication_and_approval(self) -> None:
        for relative in ("README.md", *REVIEW_PAGES):
            for claim in (
                "- Release status: Published.",
                "Published: August 11, 2026 at 4:00 UTC.",
                "- Candidate metadata: Not published.",
                "- Artifact review: Passed.",
                "- Public download handoff: Enabled.",
                "- Product preview approval: Granted.",
            ):
                with self.subTest(page=relative, claim=claim), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._write_review_fixture(root)
                    path = root / relative
                    path.write_text(path.read_text(encoding="utf-8") + "\n" + claim + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "conflicting publication status|stale or repeated"):
                        self._verify_entry_fixture(root)

    def test_review_docs_reject_stale_candidate_dates(self) -> None:
        for relative in ("STATUS.md", "DOWNLOAD.md", "NOW/current-status.md"):
            for append in (False, True):
                with self.subTest(page=relative, append=append), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    packet = self._write_review_fixture(root)
                    path = root / relative
                    content = path.read_text(encoding="utf-8")
                    current_line = f"- Candidate metadata published: {packet['published_at']}."
                    self.assertIn(current_line, content)
                    stale_line = "- Candidate metadata published: January 1, 2000 at 0:00 UTC."
                    content = content + "\n" + stale_line if append else content.replace(current_line, stale_line)
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "missing required|conflicting publication status"):
                        self._verify_entry_fixture(root)

    def test_available_docs_still_require_the_release_publication_date(self) -> None:
        for decision in ("preview_ready", "stable_ready"):
            for relative in ("STATUS.md", "DOWNLOAD.md", "NOW/current-status.md"):
                with self.subTest(decision=decision, page=relative), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._write_entry_fixture(root, decision)
                    path = root / relative
                    path.write_text(
                        path.read_text(encoding="utf-8").replace(
                            "Published: June 21, 2026 at 5:53 UTC.",
                            "Candidate metadata published: June 21, 2026 at 5:53 UTC.",
                        ),
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(ValueError, "missing required"):
                        self._verify_entry_fixture(root)

    def test_main_accepts_available_platforms_key(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=["macOS"],
                missing_installer_lane_line="macOS does not have a normal installer yet.",
                architecture_scope_line="Desktop downloads are available for Windows x64 and Linux x64 only.",
                download_warning_line="macOS currently has archive previews only.",
                migration_preview_line="Today you can try the current builds on Windows and Linux.",
                migration_wait_line="If you rely on macOS as your main platform, wait before switching full time.",
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_accepts_review_required_withheld_copy(self) -> None:
        banner = (
            "Release review required. Public availability claims remain paused until one "
            "immutable snapshot converges."
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line=(
                    "Windows and Linux artifact metadata is listed for review; "
                    "download handoff is withheld."
                ),
                available_platforms=["Windows", "Linux"],
                missing_platforms=["macOS"],
                missing_installer_lane_line="macOS does not have a normal installer yet.",
                architecture_scope_line=(
                    "Desktop artifact metadata is recorded for Windows and Linux; "
                    "this is not a download-availability claim."
                ),
                download_warning_line="There is no public macOS download in this reviewed snapshot.",
                migration_preview_line=(
                    "Do not switch based on this guide yet; artifact metadata is inspectable, "
                    "but download handoff remains withheld."
                ),
                migration_wait_line=(
                    "If you rely on macOS as your main platform, wait before switching full time."
                ),
                decision_status="review_required",
                review_banner=banner,
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                MODULE._verify_document_content()

                (root / "README.md").write_text(
                    (root / "README.md").read_text(encoding="utf-8")
                    + "\nWindows and Linux downloads are posted.\n",
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "availability claim"):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_fails_when_migration_preview_line_drifts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=["macOS"],
                missing_installer_lane_line="macOS does not have a normal installer yet.",
                architecture_scope_line="Desktop downloads are available for Windows x64 and Linux x64 only.",
                download_warning_line="macOS currently has archive previews only.",
                migration_preview_line="Today you can try preview builds on Windows and Linux.",
                migration_wait_line="If you rely on macOS as your main platform, wait before switching full time.",
            )
            (root / "FROM_CHUMMER5A_TO_CHUMMER6.md").write_text(
                "# From Chummer5a to Chummer6\nToday you can try the current builds on Windows.\nIf you rely on macOS as your main platform, wait before switching full time.\n",
                encoding="utf-8",
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                with self.assertRaises(ValueError):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_fails_when_public_docs_keep_stale_release_noise(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=["macOS"],
                missing_installer_lane_line="macOS does not have a normal installer yet.",
                architecture_scope_line="Desktop downloads are available for Windows x64 and Linux x64 only.",
                download_warning_line="No current download blocker is listed for these installers.",
                migration_preview_line="Today you can try the current builds on Windows and Linux.",
                migration_wait_line="If you rely on macOS as your main platform, wait before switching full time.",
            )
            (root / "DOWNLOAD.md").write_text(
                (root / "DOWNLOAD.md").read_text(encoding="utf-8")
                + "\nRelease status is missing or stale on this shelf, so preview publication is visible but not yet gold-ready.\n"
                + "Use a portable package only for recovery.\n",
                encoding="utf-8",
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                with self.assertRaises(ValueError):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_accepts_macos_only_release_packet(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="macOS downloads are posted.",
                available_platforms=["macOS"],
                missing_platforms=[],
                missing_installer_lane_line="Normal installers are available on every promised desktop platform.",
                architecture_scope_line="Desktop downloads are available for macOS ARM64 only.",
                download_warning_line="This release is still changing.",
                migration_preview_line="Today you can try the current builds on macOS.",
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_fails_when_linux_source_build_gate_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=[],
                missing_installer_lane_line="Normal installers are available on every promised desktop platform.",
                architecture_scope_line="Desktop downloads are available for Linux x64 and Windows x64 only.",
                download_warning_line="No current download blocker is listed for these installers.",
                migration_preview_line="Today you can try the current builds on Windows and Linux.",
            )
            packet_path = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            packet.pop("linux_source_build_gate", None)
            packet_path.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = packet_path
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                with self.assertRaises(ValueError):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_fails_when_macos_source_build_contract_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=[],
                missing_installer_lane_line="Normal installers are available on every promised desktop platform.",
                architecture_scope_line="Desktop downloads are available for Linux x64 and Windows x64 only.",
                download_warning_line="No current download blocker is listed for these installers.",
                migration_preview_line="Today you can try the current builds on Windows and Linux.",
            )
            packet_path = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            packet.pop("macos_source_build_contract", None)
            packet_path.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = packet_path
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                with self.assertRaises(ValueError):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_fails_when_download_reintroduces_github_release_link(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=[],
                missing_installer_lane_line="Normal installers are available on every promised desktop platform.",
                architecture_scope_line="Desktop downloads are available for Linux x64 and Windows x64 only.",
                download_warning_line="Preview caveats still apply.",
                migration_preview_line="Today you can try the current builds on Windows and Linux.",
            )
            (root / "DOWNLOAD.md").write_text(
                (root / "DOWNLOAD.md").read_text(encoding="utf-8")
                + "\n- [Raw GitHub releases](https://github.com/ArchonMegalon/Chummer6/releases)\n",
                encoding="utf-8",
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                with self.assertRaises(ValueError):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_main_fails_when_download_published_line_drifts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._write_fixture(
                root,
                shelf_truth_line="Windows and Linux downloads are posted.",
                available_platforms=["Windows", "Linux"],
                missing_platforms=[],
                missing_installer_lane_line="Normal installers are available on every promised desktop platform.",
                architecture_scope_line="Desktop downloads are available for Linux x64 and Windows x64 only.",
                download_warning_line="Preview caveats still apply.",
                migration_preview_line="Today you can try the current builds on Windows and Linux.",
            )
            download_path = root / "DOWNLOAD.md"
            download_path.write_text(
                download_path.read_text(encoding="utf-8").replace(
                    "Published: June 21, 2026 at 5:53 UTC.",
                    "Published: June 20, 2026 at 9:00 UTC.",
                ),
                encoding="utf-8",
            )
            original_root = MODULE.REPO_ROOT
            original_packet = MODULE.PACKET_PATH
            original_readme = MODULE.README_PATH
            original_status = MODULE.STATUS_PATH
            original_download = MODULE.DOWNLOAD_PATH
            original_migration = MODULE.MIGRATION_PATH
            try:
                MODULE.REPO_ROOT = root
                MODULE.PACKET_PATH = root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
                MODULE.README_PATH = root / "README.md"
                MODULE.STATUS_PATH = root / "STATUS.md"
                MODULE.DOWNLOAD_PATH = root / "DOWNLOAD.md"
                MODULE.MIGRATION_PATH = root / "FROM_CHUMMER5A_TO_CHUMMER6.md"
                with self.assertRaises(ValueError):
                    MODULE._verify_document_content()
            finally:
                MODULE.REPO_ROOT = original_root
                MODULE.PACKET_PATH = original_packet
                MODULE.README_PATH = original_readme
                MODULE.STATUS_PATH = original_status
                MODULE.DOWNLOAD_PATH = original_download
                MODULE.MIGRATION_PATH = original_migration

    def test_download_opening_is_derived_from_available_platforms(self) -> None:
        self.assertEqual(MODULE._download_opening(["macOS"]), "macOS downloads start on `chummer.run`.")
        self.assertEqual(
            MODULE._download_opening(["Linux", "Windows", "macOS"]),
            "Linux, Windows, and macOS downloads start on `chummer.run`.",
        )
        self.assertEqual(
            MODULE._download_opening([]),
            "Public downloads start on `chummer.run` when a release is posted.",
        )

    def test_registry_alignment_has_no_production_bypass_keyword(self) -> None:
        with self.assertRaises(TypeError):
            MODULE.main([], verify_registry_alignment=False)

    def test_every_invocation_requires_explicit_authority_flags(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            MODULE.main([])
        self.assertEqual(raised.exception.code, 2)

    def test_gold_copy_requires_stable_ready_authority(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            packet_path = Path(temp_dir) / "packet.json"
            packet_path.write_text(
                json.dumps(
                    {
                        "authority": {"releaseDecisionStatus": "preview_ready"},
                        "phase_label": "Gold-supported release",
                        "release_decision_status": "preview_ready",
                        "release_posture": "preview_ready",
                    }
                ),
                encoding="utf-8",
            )
            original_packet = MODULE.PACKET_PATH
            try:
                MODULE.PACKET_PATH = packet_path
                with self.assertRaisesRegex(ValueError, "stable_ready"):
                    MODULE._verify_document_content()
            finally:
                MODULE.PACKET_PATH = original_packet


if __name__ == "__main__":
    unittest.main()
