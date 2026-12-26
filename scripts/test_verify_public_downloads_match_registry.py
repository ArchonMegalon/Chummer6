#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))
from release_authority_fixture import write_authority_fixture


SCRIPT_PATH = Path(__file__).resolve().parent / "verify_public_downloads_match_registry.py"
SPEC = importlib.util.spec_from_file_location("verify_public_downloads_match_registry_module", SCRIPT_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

SNAPSHOT_NOTICE = (
    "> This guide describes a reviewed snapshot. For separately listed previews and their "
    "checksums, use [official downloads](https://chummer.run/downloads). Always match the "
    "checksum to the exact build."
)


class VerifyPublicDownloadsMatchRegistryTests(unittest.TestCase):
    def test_checked_in_download_matrix_matches_the_local_packet(self) -> None:
        # This checks the generated document against its frozen inputs. The
        # release workflow separately authenticates the Registry snapshot.
        packet = REPO_ROOT / ".guide-internal/receipts/CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
        authority = json.loads(packet.read_text(encoding="utf-8"))["authority"]
        MODULE._verify_download_artifacts(
            (REPO_ROOT / "DOWNLOAD.md").read_text(encoding="utf-8"),
            authority,
            authority["artifacts"],
            review_required=MODULE._authority_requires_review(authority),
        )

    def test_review_route_cannot_be_clickable_or_listed_twice(self) -> None:
        route = "/downloads/install/avalonia-win-x64-installer"
        literal = f"- Withheld route `{route}`"
        for variant in (
            f"- Withheld route [Open](https://chummer.run{route})",
            f"- Withheld route [Open]({route})",
            literal + "\n" + literal,
        ):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as temp_dir:
                root, authority = self._write_fixture(Path(temp_dir), decision_status="review_required")
                path = root / "DOWNLOAD.md"
                original = path.read_text(encoding="utf-8")
                self.assertIn(literal, original)
                path.write_text(original.replace(literal, variant), encoding="utf-8")
                with self._module_paths(root), self.assertRaisesRegex(ValueError, "download handoff|duplicate"):
                    MODULE.main(self._args(authority, "review_required"))

    def _write_fixture(self, root: Path, *, decision_status: str = "preview_ready"):
        authority = write_authority_fixture(
            root / "authority",
            decision_status=decision_status,
        )
        resolved = MODULE.resolve_release_authority(
            authority.current_path,
            registry_commit=authority.registry_commit,
            expected_release_decision_status=decision_status,
        )
        docs_root = root / "Chummer6"
        receipts_root = docs_root / ".guide-internal" / "receipts"
        receipts_root.mkdir(parents=True)
        artifacts = MODULE.authority_artifacts(resolved.authority)
        available = ["Linux", "Windows"]
        missing = ["macOS"]
        review_required = decision_status == "review_required"
        packet = {
            "architecture_scope_line": (
                MODULE._review_architecture_scope_line(available)
                if review_required
                else MODULE._architecture_scope_line(artifacts)
            ),
            "authority": resolved.authority,
            "authority_source": resolved.authority_source,
            "available_platforms": available,
            "generated_from": resolved.served_mirror,
            "missing_installer_lane_line": MODULE._missing_installer_lane_line(missing),
            "missing_platforms": missing,
            "required_platforms": available,
            "served_mirror": resolved.served_mirror,
            "shelf_truth_line": (
                MODULE._review_shelf_truth_line(available)
                if review_required
                else "Linux and Windows downloads are posted."
            ),
        }
        (receipts_root / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json").write_text(
            json.dumps(packet, indent=2) + "\n",
            encoding="utf-8",
        )
        download_text = (
            f"""# Download

{SNAPSHOT_NOTICE}

Linux and Windows artifact metadata is listed for review on `chummer.run`; download handoff is withheld.

## Reviewed candidate snapshot

- Linux and Windows artifact metadata is listed for review; download handoff is withheld.

## Reviewed snapshot build matrix

### Windows

- Windows x64 installer.
- status: Listed for review; download handoff is withheld.
- Withheld route `/downloads/install/avalonia-win-x64-installer`
- Size: 2.6 MiB (2734106 bytes)
- Access: Listed for review; download handoff withheld.

### Linux

- Linux x64 installer.
- status: Listed for review; download handoff is withheld.
- Withheld route `/downloads/install/avalonia-linux-x64-installer`
- Size: 35.3 MiB (37024862 bytes)
- Access: Listed for review; download handoff withheld.

### macOS

- There is no public macOS download in this reviewed snapshot.

## SHA256

- Linux x64: `5c8518f0f7f24b3f7101ff6fcea0fe33f012b4dfb03704f5bdf0067571f2d70b`
- Windows x64: `80655fd79a096cd7714910d7b38f7741eea01f82ada96dc6a2a097951997d91a`
"""
            if review_required
            else """# Download

## Current public download

- Linux and Windows downloads are posted.

## Current build matrix

### Windows

- Windows x64 installer.
- Download: [Open download](https://chummer.run/downloads/install/avalonia-win-x64-installer)
- File: `chummer-avalonia-win-x64-installer.exe`
- Size: 2.6 MiB (2734106 bytes)
- Access: Public download.

### Linux

- Linux x64 installer.
- Download: [Open download](https://chummer.run/downloads/install/avalonia-linux-x64-installer)
- File: `chummer-avalonia-linux-x64-installer.deb`
- Size: 35.3 MiB (37024862 bytes)
- Access: Public download.

### macOS

- There is no public macOS download today.

## SHA256

- Linux x64: `5c8518f0f7f24b3f7101ff6fcea0fe33f012b4dfb03704f5bdf0067571f2d70b`
- Windows x64: `80655fd79a096cd7714910d7b38f7741eea01f82ada96dc6a2a097951997d91a`
"""
        )
        (docs_root / "DOWNLOAD.md").write_text(
            download_text,
            encoding="utf-8",
        )
        (docs_root / "STATUS.md").write_text(
            "\n".join(
                [
                    "# Status",
                    *([SNAPSHOT_NOTICE, "## Reviewed candidate snapshot"] if review_required else []),
                    packet["shelf_truth_line"],
                    packet["architecture_scope_line"],
                    packet["missing_installer_lane_line"],
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        return docs_root, authority

    @contextmanager
    def _module_paths(self, docs_root: Path):
        originals = (MODULE.REPO_ROOT, MODULE.DOWNLOAD_PATH, MODULE.STATUS_PATH, MODULE.PACKET_PATH)
        MODULE.REPO_ROOT = docs_root
        MODULE.DOWNLOAD_PATH = docs_root / "DOWNLOAD.md"
        MODULE.STATUS_PATH = docs_root / "STATUS.md"
        MODULE.PACKET_PATH = (
            docs_root / ".guide-internal" / "receipts" / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
        )
        try:
            yield
        finally:
            MODULE.REPO_ROOT, MODULE.DOWNLOAD_PATH, MODULE.STATUS_PATH, MODULE.PACKET_PATH = originals

    @staticmethod
    def _args(authority, decision_status: str = "preview_ready") -> list[str]:
        return [
            "--authority-current",
            str(authority.current_path),
            "--registry-commit",
            authority.registry_commit,
            "--expected-release-decision-status",
            decision_status,
        ]

    def test_main_accepts_exact_snapshot_aligned_docs(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            with self._module_paths(docs_root):
                self.assertEqual(MODULE.main(self._args(authority)), 0)

    def test_main_accepts_review_required_metadata_with_withheld_routes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(
                Path(temp_dir),
                decision_status="review_required",
            )
            with self._module_paths(docs_root):
                self.assertEqual(
                    MODULE.main(self._args(authority, "review_required")),
                    0,
                )

    def test_review_required_docs_reject_open_download_copy(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(
                Path(temp_dir),
                decision_status="review_required",
            )
            download = docs_root / "DOWNLOAD.md"
            download.write_text(
                download.read_text(encoding="utf-8")
                + "\n- Download: [Open download](https://chummer.run/downloads/install/avalonia-win-x64-installer)\n",
                encoding="utf-8",
            )
            with self._module_paths(docs_root), self.assertRaisesRegex(
                ValueError,
                "availability claim",
            ):
                MODULE.main(self._args(authority, "review_required"))

    def test_review_snapshot_headings_preserve_exact_artifact_checks(self) -> None:
        for heading in (
            "## Current build matrix",
            "## Reviewed snapshot build matrix",
            "## Reviewed candidate snapshot build matrix",
            "## Snapshot build matrix",
        ):
            with self.subTest(heading=heading), tempfile.TemporaryDirectory() as temp_dir:
                docs_root, authority = self._write_fixture(Path(temp_dir), decision_status="review_required")
                download = docs_root / "DOWNLOAD.md"
                download.write_text(
                    download.read_text(encoding="utf-8").replace("## Reviewed snapshot build matrix", heading),
                    encoding="utf-8",
                )
                with self._module_paths(docs_root):
                    self.assertEqual(MODULE.main(self._args(authority, "review_required")), 0)

    def test_review_notice_does_not_authorize_artifact_changes(self) -> None:
        for old, new, error in (
            ("2734106 bytes", "2734107 bytes", "size"),
            (
                "5c8518f0f7f24b3f7101ff6fcea0fe33f012b4dfb03704f5bdf0067571f2d70b",
                "f" * 64,
                "SHA256",
            ),
            (
                "/downloads/install/avalonia-win-x64-installer",
                "/downloads/install/another-build",
                "publicInstallRoute",
            ),
            (
                "status: Listed for review; download handoff is withheld.",
                "status: Approved for public download.",
                "status",
            ),
            (
                "Access: Listed for review; download handoff withheld.",
                "Access: Public download.",
                "availability claim",
            ),
        ):
            with self.subTest(change=new), tempfile.TemporaryDirectory() as temp_dir:
                docs_root, authority = self._write_fixture(Path(temp_dir), decision_status="review_required")
                download = docs_root / "DOWNLOAD.md"
                download.write_text(download.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
                with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, error):
                    MODULE.main(self._args(authority, "review_required"))

    def test_review_registry_reader_requires_snapshot_notices_and_scoped_candidate_copy(self) -> None:
        for relative in ("DOWNLOAD.md", "STATUS.md"):
            for old, new, error in (
                (SNAPSHOT_NOTICE, "", "snapshot notice"),
                (SNAPSHOT_NOTICE, SNAPSHOT_NOTICE + "\n" + SNAPSHOT_NOTICE, "snapshot notice"),
                ("## Reviewed candidate snapshot", "## Current release", "outside a snapshot section"),
            ):
                with self.subTest(page=relative, change=new), tempfile.TemporaryDirectory() as temp_dir:
                    docs_root, authority = self._write_fixture(Path(temp_dir), decision_status="review_required")
                    path = docs_root / relative
                    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
                    with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, error):
                        MODULE.main(self._args(authority, "review_required"))

    def test_review_macos_absence_is_limited_to_the_snapshot(self) -> None:
        for replacement in (
            "There is no public macOS download today.",
            "There is no public macOS download.",
        ):
            with self.subTest(copy=replacement), tempfile.TemporaryDirectory() as temp_dir:
                docs_root, authority = self._write_fixture(Path(temp_dir), decision_status="review_required")
                download = docs_root / "DOWNLOAD.md"
                download.write_text(
                    download.read_text(encoding="utf-8").replace(
                        "There is no public macOS download in this reviewed snapshot.", replacement,
                    ), encoding="utf-8",
                )
                with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, "today|missing required"):
                    MODULE.main(self._args(authority, "review_required"))

    def test_main_accepts_stable_routes_without_exposing_immutable_file_names(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            download = docs_root / "DOWNLOAD.md"
            download.write_text(
                "\n".join(
                    line
                    for line in download.read_text(encoding="utf-8").splitlines()
                    if not line.startswith("- File: ")
                )
                + "\n",
                encoding="utf-8",
            )
            with self._module_paths(docs_root):
                self.assertEqual(MODULE.main(self._args(authority)), 0)

    def test_main_fails_when_download_sha_drifts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            download = docs_root / "DOWNLOAD.md"
            download.write_text(
                download.read_text(encoding="utf-8").replace(
                    "5c8518f0f7f24b3f7101ff6fcea0fe33f012b4dfb03704f5bdf0067571f2d70b",
                    "a" * 64,
                ),
                encoding="utf-8",
            )
            with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, "SHA256"):
                MODULE.main(self._args(authority))

    def test_main_rejects_generation_download_url_in_public_docs(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            download = docs_root / "DOWNLOAD.md"
            download.write_text(
                download.read_text(encoding="utf-8").replace(
                    "https://chummer.run/downloads/install/avalonia-linux-x64-installer",
                    "https://chummer.run/downloads/g/generation-1/files/chummer-avalonia-linux-x64-installer.deb",
                ),
                encoding="utf-8",
            )
            with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, "publicInstallRoute"):
                MODULE.main(self._args(authority))

    def test_main_rejects_wrong_literal_file_name_even_when_route_matches(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            download = docs_root / "DOWNLOAD.md"
            download.write_text(
                download.read_text(encoding="utf-8").replace(
                    "`chummer-avalonia-win-x64-installer.exe`",
                    "`wrong.exe`",
                ),
                encoding="utf-8",
            )
            with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, "file"):
                MODULE.main(self._args(authority))

    def test_main_rejects_extra_documented_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            download = docs_root / "DOWNLOAD.md"
            download.write_text(
                download.read_text(encoding="utf-8").replace(
                    "### macOS",
                    "- Unapproved Recovery Archive.\n"
                    "- Download: [Open download](https://chummer.run/downloads/install/recovery)\n"
                    "- File: `recovery.zip`\n"
                    "- Size: 10 bytes\n"
                    "- Access: Public download.\n\n"
                    "### macOS",
                ),
                encoding="utf-8",
            )
            with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, "row count"):
                MODULE.main(self._args(authority))

    def test_main_rejects_packet_authority_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            docs_root, authority = self._write_fixture(Path(temp_dir))
            packet_path = (
                docs_root / ".guide-internal" / "receipts" / "CHUMMER6_PUBLIC_RELEASE_TRUTH_PACKET.generated.json"
            )
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            packet["authority"]["artifactCount"] = 0
            packet_path.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
            with self._module_paths(docs_root), self.assertRaisesRegex(ValueError, "authority drifted"):
                MODULE.main(self._args(authority))

    def test_main_requires_strict_authority_without_release_marker(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            MODULE.main([])
        self.assertEqual(raised.exception.code, 2)

    def test_legacy_manifest_flag_cannot_bypass_snapshot_authority(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            MODULE.main(["--authority-manifest", "/tmp/manifest.json"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
