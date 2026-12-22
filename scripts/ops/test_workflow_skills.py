"""Unit tests for avd-ops workflow skills and bundled stdlib helpers."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = ROOT / ".claude" / "skills"


def _load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PR_PREFLIGHT = _load_module(
    "avd_ops_pr_preflight", SKILLS_DIR / "avd-ops-pr-ship" / "scripts" / "pr_preflight.py"
)
RELEASE_PREFLIGHT = _load_module(
    "avd_ops_release_preflight",
    SKILLS_DIR / "avd-ops-release-train" / "scripts" / "release_preflight.py",
)
AUDIT_FAMILY_PINS = _load_module(
    "avd_ops_audit_family_pins",
    SKILLS_DIR / "avd-ops-family-sync" / "scripts" / "audit_family_pins.py",
)
CADENCE_SNAPSHOT = _load_module(
    "avd_ops_cadence_snapshot",
    SKILLS_DIR / "avd-ops-org-cadence" / "scripts" / "cadence_snapshot.py",
)


def _parse_frontmatter(md_text: str) -> dict[str, str]:
    m = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n", md_text)
    if not m:
        return {}
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.+?)\s*$", line)
        if kv:
            meta[kv.group(1)] = kv.group(2).strip().strip('"').strip("'")
    return meta


class SkillMetadataTests(unittest.TestCase):
    def test_agents_skills_json_registers_claude_skills(self):
        cfg_path = ROOT / ".agents" / "skills.json"
        self.assertTrue(cfg_path.is_file(), ".agents/skills.json must exist")
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        paths = [e.get("path") for e in cfg.get("entries", []) if isinstance(e, dict)]
        self.assertIn(".claude/skills", paths)

    def test_all_skills_have_valid_frontmatter_and_links(self):
        skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
        self.assertGreaterEqual(len(skill_dirs), 6)
        link_re = re.compile(r"\]\((\./(?:references|scripts)/[^)#]+)(?:#[^)]*)?\)")
        for sdir in skill_dirs:
            skill_md = sdir / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"missing SKILL.md in {sdir.name}")
            text = skill_md.read_text(encoding="utf-8")
            meta = _parse_frontmatter(text)
            self.assertEqual(meta.get("name"), sdir.name, f"name mismatch in {skill_md}")
            self.assertTrue(meta.get("description"), f"missing description in {skill_md}")
            for rel_target in link_re.findall(text):
                resolved = (sdir / rel_target).resolve()
                self.assertTrue(resolved.is_file(), f"broken link {rel_target} in {skill_md}")


class PrPreflightTests(unittest.TestCase):
    def test_plan_build_steps_topological_order(self):
        cases = [
            (["docs/knowledge/curation.md"], ["kb-build", "build-docs", "build-agent-readiness", "build-llms"]),
            (["docs/blog/post.md"], ["build-blog", "build-agent-readiness"]),
            (["credits.json"], ["build-credits", "apply-shell"]),
            (
                ["scripts/site/shell.mjs"],
                [
                    "apply-shell",
                    "build-docs",
                    "build-blog",
                    "build-releases",
                    "build-roadmap",
                    "build-agent-readiness",
                    "build-llms",
                ],
            ),
            (["platform-release.json"], ["build-releases", "build-agent-readiness"]),
            (["repos.json"], ["build-docs", "build-releases", "build-agent-readiness", "build-llms"]),
            (["site/assets/avd-ops.css"], ["design-manifest", "build-kit"]),
            (["brand/profile.json"], ["brand-lockups"]),
            (["./docs/blog/post.md"], ["build-blog", "build-agent-readiness"]),
        ]
        for changed, expected in cases:
            got = [name for name, _ in PR_PREFLIGHT.plan_build_steps(changed)]
            self.assertEqual(got, expected, f"unexpected plan for {changed}")

    def test_norm_preserves_dot_directories(self):
        self.assertEqual(PR_PREFLIGHT._norm(".claude/skills/foo/SKILL.md"), ".claude/skills/foo/SKILL.md")
        self.assertEqual(PR_PREFLIGHT._norm("./.agents/skills.json"), ".agents/skills.json")
        self.assertEqual(PR_PREFLIGHT._norm(".\\docs\\knowledge\\a.md"), "docs/knowledge/a.md")

    def test_check_kb_capture_local(self):
        ok_code_no_kb, _ = PR_PREFLIGHT.check_kb_capture_local(ROOT, ["scripts/ops/foo.py"], pr_body="")
        self.assertFalse(ok_code_no_kb)

        ok_with_reason, _ = PR_PREFLIGHT.check_kb_capture_local(
            ROOT, ["scripts/ops/foo.py"], pr_body="No KB entry: synthetic test fixture"
        )
        self.assertTrue(ok_with_reason)

        ok_with_kb_edit, _ = PR_PREFLIGHT.check_kb_capture_local(
            ROOT, ["scripts/ops/foo.py", "docs/knowledge/curation.md"], pr_body=""
        )
        self.assertTrue(ok_with_kb_edit)


class ReleasePreflightTests(unittest.TestCase):
    def test_inspect_changelog_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = RELEASE_PREFLIGHT.inspect_changelog(root / "CHANGELOG.md")
            self.assertFalse(missing["exists"])

            populated = root / "populated.md"
            populated.write_text(
                "# Changelog\n\n## [Unreleased]\n### Added\n- New check\n\n## [1.2.0] - 2026-11-20\n- Initial\n",
                encoding="utf-8",
            )
            info = RELEASE_PREFLIGHT.inspect_changelog(populated)
            self.assertTrue(info["exists"])
            self.assertTrue(info["hasUnreleased"])
            self.assertEqual(info["unreleasedLines"], 2)
            self.assertEqual(info["latestVersion"], "1.2.0")

            empty = root / "empty.md"
            empty.write_text("# Changelog\n\n## Unreleased\n\n## [0.1.0] - 2026-10-01\n- First\n", encoding="utf-8")
            empty_info = RELEASE_PREFLIGHT.inspect_changelog(empty)
            self.assertTrue(empty_info["hasUnreleased"])
            self.assertEqual(empty_info["unreleasedLines"], 0)
            self.assertEqual(empty_info["latestVersion"], "0.1.0")

    def test_parse_makefile_pins_and_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            mf = Path(tmp) / "Makefile"
            mf.write_text("LZ_REF ?= v1.1.0\nCS_REF ?= v1.2.0\nASSESS_REF ?= v4.6.0\n", encoding="utf-8")
            self.assertEqual(
                RELEASE_PREFLIGHT.parse_makefile_pins(mf),
                {"LZ_REF": "v1.1.0", "CS_REF": "v1.2.0", "ASSESS_REF": "v4.6.0"},
            )
        self.assertIn("3-part SemVer", RELEASE_PREFLIGHT.specialized_gate_for("avd-assess"))
        self.assertIn("master", RELEASE_PREFLIGHT.specialized_gate_for("avd-landing-zone"))
        self.assertIn("reusable-release.yml", RELEASE_PREFLIGHT.specialized_gate_for("avd-linecheck"))

    def test_build_tag_commands_skips_parked_and_clean(self):
        cmds = RELEASE_PREFLIGHT.build_tag_commands(
            [
                {"name": "avd-hcl", "branch": "main", "maturity": "parked", "tag": "v0.1.0", "aheadBy": 5, "suggestedTag": "v0.2.0"},
                {"name": "avd-linecheck", "branch": "main", "maturity": "pre-beta", "tag": "v0.1.0", "aheadBy": 0, "suggestedTag": "v0.1.0"},
                {"name": "avd-landing-zone", "branch": "master", "maturity": "proven", "tag": "v1.0.0", "aheadBy": 3, "suggestedTag": "v1.1.0"},
            ]
        )
        self.assertEqual(len(cmds), 1)
        self.assertIn("checkout master", cmds[0])
        self.assertIn("tag -a v1.1.0", cmds[0])


class AuditFamilyPinsTests(unittest.TestCase):
    def test_scan_reusable_workflows_statuses(self):
        target = "a" * 40
        older = "b" * 40
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "hygiene.yml").write_text(
                f"jobs:\n  h:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@{target}\n    with:\n      tools-ref: '{target}'\n",
                encoding="utf-8",
            )
            (wf_dir / "behind.yml").write_text(
                f"jobs:\n  b:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-kb-capture.yml@{older}\n    with:\n      tools-ref: '{older}'\n",
                encoding="utf-8",
            )
            (wf_dir / "mismatch.yml").write_text(
                f"jobs:\n  m:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@{target}\n    with:\n      tools-ref: '{older}'\n",
                encoding="utf-8",
            )
            (wf_dir / "unpinned.yml").write_text(
                "jobs:\n  u:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-release.yml@main\n",
                encoding="utf-8",
            )
            (wf_dir / "local.yml").write_text(
                "jobs:\n  l:\n    uses: ./.github/workflows/reusable-hygiene.yml\n",
                encoding="utf-8",
            )

            rows = AUDIT_FAMILY_PINS.scan_reusable_workflows(repo, "example-repo", target)
            by_file = {r["file"].split("/")[-1]: r["status"] for r in rows}
            self.assertEqual(by_file["hygiene.yml"], "in-sync")
            self.assertEqual(by_file["behind.yml"], "behind")
            self.assertEqual(by_file["mismatch.yml"], "tools-ref-mismatch")
            self.assertEqual(by_file["unpinned.yml"], "unpinned")
            self.assertNotIn("local.yml", by_file)

    def test_scan_reusable_workflows_content_aware_min_sha(self):
        target = "c" * 40
        pinned_newer = "b" * 40
        pinned_older = "a" * 40
        min_sha = "d" * 40
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "ok.yml").write_text(
                f"jobs:\n  h:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@{pinned_newer}\n    with:\n      tools-ref: '{pinned_newer}'\n",
                encoding="utf-8",
            )
            (wf_dir / "old.yml").write_text(
                f"jobs:\n  r:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-release.yml@{pinned_older}\n",
                encoding="utf-8",
            )
            rows = AUDIT_FAMILY_PINS.scan_reusable_workflows(
                repo,
                "example-repo",
                target,
                workflow_min_shas={"reusable-hygiene.yml": min_sha, "reusable-release.yml": min_sha},
                ancestor_fn=lambda anc, desc: anc == min_sha and desc == pinned_newer,
            )
            by_file = {r["file"].split("/")[-1]: r["status"] for r in rows}
            self.assertEqual(by_file["ok.yml"], "in-sync")
            self.assertEqual(by_file["old.yml"], "behind")

    def test_compare_makefile_to_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mf = root / "Makefile"
            mf.write_text("LZ_REF ?= v1.0.0\nCS_REF ?= v1.1.0\nASSESS_REF ?= v4.0.0\n", encoding="utf-8")
            bom = root / "platform-release.json"
            bom.write_text(
                json.dumps(
                    {
                        "repos": [
                            {"name": "avd-landing-zone", "tag": "v1.0.0"},
                            {"name": "avd-current-state", "tag": "v1.0.0"},
                            {"name": "avd-assess", "tag": "v4.0.0"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            rows = AUDIT_FAMILY_PINS.compare_makefile_to_manifest(mf, bom)
            by_var = {r["var"]: r["status"] for r in rows}
            self.assertEqual(by_var, {"LZ_REF": "in-sync", "CS_REF": "drift", "ASSESS_REF": "in-sync"})


class CadenceSnapshotTests(unittest.TestCase):
    def test_inspect_local_repo_clean_dirty_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = CADENCE_SNAPSHOT.inspect_local_repo(root / "nope", "nope")
            self.assertFalse(missing["present"])
            self.assertEqual(missing["status"], "missing")

            repo = root / "sample"
            repo.mkdir()
            subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
            readme = repo / "README.md"
            readme.write_text("# Sample\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

            clean = CADENCE_SNAPSHOT.inspect_local_repo(repo, "sample", "main")
            self.assertTrue(clean["present"])
            self.assertEqual(clean["status"], "clean")
            self.assertEqual(clean["dirtyCount"], 0)

            readme.write_text("# Sample dirty\n", encoding="utf-8")
            dirty = CADENCE_SNAPSHOT.inspect_local_repo(repo, "sample", "main")
            self.assertEqual(dirty["status"], "dirty")
            self.assertEqual(dirty["dirtyCount"], 1)

    def test_render_markdown_includes_sections(self):
        md = CADENCE_SNAPSHOT.render_markdown(
            {
                "mode": "offline",
                "localRepos": [
                    {"name": "avd-ops", "present": True, "branch": "main", "dirtyCount": 0, "ahead": 0, "behind": 0, "status": "clean"}
                ],
                "trackingIssues": [],
                "sweep": None,
            }
        )
        self.assertIn("avd-ops Cadence Snapshot", md)
        self.assertIn("`avd-ops`", md)
        self.assertIn("None open.", md)


if __name__ == "__main__":
    unittest.main()
