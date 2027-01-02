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
from unittest import mock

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
RUNNER_DOCTOR = _load_module(
    "avd_ops_runner_doctor",
    SKILLS_DIR / "avd-ops-wsl-runner" / "scripts" / "runner_doctor.py",
)
GH_ORG_AUDIT = _load_module(
    "avd_ops_gh_org_audit",
    SKILLS_DIR / "avd-ops-gh-governance" / "scripts" / "gh_org_audit.py",
)
CHECK_HYGIENE = GH_ORG_AUDIT._load_hygiene_module(ROOT)
assert CHECK_HYGIENE is not None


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
        self.assertGreaterEqual(len(skill_dirs), 8)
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
                    "build-security",
                    "build-agent-readiness",
                    "build-llms",
                ],
            ),
            (["platform-release.json"], ["build-releases", "build-agent-readiness"]),
            (["repos.json"], ["build-docs", "build-releases", "build-security", "build-agent-readiness", "build-llms"]),
            (["site/assets/avd-ops.css"], ["design-manifest", "build-kit"]),
            (["brand/profile.json"], ["brand-lockups"]),
            (["./docs/blog/post.md"], ["build-blog", "build-agent-readiness"]),
            (["scripts/site/build-blog.mjs"], ["build-blog", "build-agent-readiness"]),
            (["scripts/site/build-docs.mjs"], ["build-docs", "build-agent-readiness", "build-llms"]),
            (["scripts/site/build-releases.mjs"], ["build-releases", "build-agent-readiness"]),
            (["scripts/site/build-roadmap.mjs"], ["build-roadmap", "build-agent-readiness"]),
            (["scripts/site/build-security.mjs"], ["build-security", "build-agent-readiness"]),
            (["site/data/threat-register.json"], ["build-security", "build-agent-readiness"]),
            (["scripts/site/build-credits.mjs"], ["build-credits", "apply-shell"]),
            (["scripts/site/design-manifest.mjs"], ["design-manifest", "build-kit"]),
            (["scripts/site/build-kit.mjs"], ["build-kit"]),
            (["scripts/site/build-agent-readiness.mjs"], ["build-agent-readiness"]),
            (["scripts/site/build-llms.mjs"], ["build-llms"]),
            (["scripts/site/brand_lockups.py"], ["brand-lockups"]),
            (["scripts/kb/build.py"], ["kb-build", "build-docs", "build-agent-readiness", "build-llms"]),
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

    def test_needs_ops_checks_detects_workflows(self):
        self.assertTrue(PR_PREFLIGHT._needs_ops_checks([".github/workflows/ci.yml"], False))

    def test_main_passes_check_workflows_to_check_hygiene(self):
        recorded: list[tuple[str, list[str]]] = []

        def fake_run_step(name: str, cmd: list[str], _root: Path, env: dict[str, str] | None = None):
            recorded.append((name, list(cmd)))
            return {"name": name, "cmd": " ".join(cmd), "returncode": 0, "ok": True, "output": ""}

        with mock.patch.object(PR_PREFLIGHT, "detect_changed_files", return_value=[".github/workflows/ci.yml"]), \
             mock.patch.object(PR_PREFLIGHT, "_run_step", side_effect=fake_run_step), \
             mock.patch.object(PR_PREFLIGHT, "check_kb_capture_local", return_value=(True, "ok")):
            rc = PR_PREFLIGHT.main(["--root", str(ROOT), "--skip-tests"])

        self.assertEqual(rc, 0)
        hygiene_cmds = [cmd for name, cmd in recorded if name == "hygiene"]
        self.assertEqual(len(hygiene_cmds), 1)
        self.assertIn("--check-workflows", hygiene_cmds[0])
        self.assertFalse(any(name == "pr-text-leaks" for name, _ in recorded))

    def test_main_runs_pr_text_leaks_and_security_page_check(self):
        recorded: list[tuple[str, list[str], dict[str, str] | None]] = []

        def fake_run_step(name: str, cmd: list[str], _root: Path, env: dict[str, str] | None = None):
            recorded.append((name, list(cmd), env))
            return {"name": name, "cmd": " ".join(cmd), "returncode": 0, "ok": True, "output": ""}

        with mock.patch.object(PR_PREFLIGHT, "detect_changed_files", return_value=["site/data/threat-register.json"]), \
             mock.patch.object(PR_PREFLIGHT, "_run_step", side_effect=fake_run_step), \
             mock.patch.object(PR_PREFLIGHT, "check_kb_capture_local", return_value=(True, "ok")):
            rc = PR_PREFLIGHT.main(["--root", str(ROOT), "--skip-tests", "--pr-title", "chore: test"])

        self.assertEqual(rc, 0)
        names = {name for name, _, _ in recorded}
        self.assertIn("pr-text-leaks", names)
        self.assertIn("security-page-check", names)
        leak_step = next(r for r in recorded if r[0] == "pr-text-leaks")
        self.assertEqual(leak_step[2]["PR_TITLE"], "chore: test")

    def test_evaluate_review_gate_valid_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_root = Path(tmp)
            missing = PR_PREFLIGHT.evaluate_review_gate(missing_root, base="origin/main")
            self.assertFalse(missing["available"])
            self.assertEqual(missing["review_mode"], "opt-in")
            self.assertFalse(missing["review_recommended"])
            self.assertFalse(missing["request_copilot_review"])
            self.assertIn("not present", missing["detail"])

        # Valid opt-in output against real script via mocked subprocess.run
        ok_payload = {
            "review_mode": "opt-in",
            "review_recommended": True,
            "request_copilot_review": False,
            "reasons": ["sensitive_path:scripts/ops/pr_review_gate.py"],
            "recommended_effort": "lite",
        }
        with mock.patch.object(
            PR_PREFLIGHT.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                args=["py"], returncode=0, stdout=json.dumps(ok_payload), stderr=""
            ),
        ):
            res_ok = PR_PREFLIGHT.evaluate_review_gate(ROOT, base="origin/main")
        self.assertTrue(res_ok["available"])
        self.assertEqual(res_ok["review_mode"], "opt-in")
        self.assertTrue(res_ok["review_recommended"])
        self.assertFalse(res_ok["request_copilot_review"])
        self.assertEqual(res_ok["recommended_effort"], "lite")

        # Verify text output logs OPT-IN RECOMMENDED when review_recommended=True and request_copilot_review=False
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with (
            mock.patch.object(PR_PREFLIGHT, "detect_changed_files", return_value=["scripts/ops/pr_review_gate.py"]),
            mock.patch.object(
                PR_PREFLIGHT,
                "_run_step",
                side_effect=lambda name, cmd, _root, env=None: {
                    "name": name,
                    "cmd": " ".join(cmd),
                    "returncode": 0,
                    "ok": True,
                    "output": "",
                },
            ),
            mock.patch.object(PR_PREFLIGHT, "check_kb_capture_local", return_value=(True, "ok")),
            mock.patch.object(
                PR_PREFLIGHT,
                "evaluate_review_gate",
                return_value={"available": True, **ok_payload},
            ),
            redirect_stdout(buf),
        ):
            rc_opt = PR_PREFLIGHT.main(["--root", str(ROOT), "--skip-tests"])
        self.assertEqual(rc_opt, 0)
        self.assertIn("OPT-IN RECOMMENDED", buf.getvalue())

        # Graceful fallback when base ref is missing / non-zero exit
        with mock.patch.object(
            PR_PREFLIGHT.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                args=["py"], returncode=1, stdout="", stderr='{"error": "missing base"}'
            ),
        ):
            res_fail = PR_PREFLIGHT.evaluate_review_gate(ROOT, base="missing-base")
        self.assertFalse(res_fail["available"])
        self.assertEqual(res_fail["review_mode"], "opt-in")
        self.assertFalse(res_fail["review_recommended"])
        self.assertFalse(res_fail["request_copilot_review"])
        self.assertIn("missing base", res_fail["detail"])

        # Graceful fallback on invalid JSON
        with mock.patch.object(
            PR_PREFLIGHT.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                args=["py"], returncode=0, stdout="not-json", stderr=""
            ),
        ):
            res_bad_json = PR_PREFLIGHT.evaluate_review_gate(ROOT, base="origin/main")
        self.assertFalse(res_bad_json["available"])
        self.assertEqual(res_bad_json["review_mode"], "opt-in")
        self.assertFalse(res_bad_json["review_recommended"])
        self.assertIn("invalid JSON", res_bad_json["detail"])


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
        self.assertIn("VERSION == ${TAG#v}", RELEASE_PREFLIGHT.specialized_gate_for("avd-inspect"))
        self.assertIn("V2 component tags", RELEASE_PREFLIGHT.specialized_gate_for("avd-toolkit"))
        self.assertIn("platform-vYYYY.MM.PATCH", RELEASE_PREFLIGHT.specialized_gate_for("avd-ops"))
        self.assertIn("reusable-release.yml", RELEASE_PREFLIGHT.specialized_gate_for("example-repo"))

    def test_build_tag_commands_skips_parked_and_clean(self):
        cmds = RELEASE_PREFLIGHT.build_tag_commands(
            [
                {"name": "example-parked", "branch": "main", "maturity": "parked", "tag": "v0.1.0", "aheadBy": 5, "suggestedTag": "v0.2.0"},
                {"name": "example-clean", "branch": "main", "maturity": "pre-beta", "tag": "v0.1.0", "aheadBy": 0, "suggestedTag": "v0.1.0"},
                {"name": "avd-inspect", "branch": "main", "maturity": "proven", "tag": "v1.8.0", "aheadBy": 1, "suggestedTag": "v1.8.1"},
            ]
        )
        self.assertEqual(len(cmds), 1)
        self.assertIn("checkout main", cmds[0])
        self.assertIn("tag -a v1.8.1", cmds[0])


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

    def test_fetch_review_stalls_empty_and_batched_graphql(self):
        calls: list[tuple[str, str, dict[str, Any] | None]] = []

        def fake_api(url: str, token: str, method: str = "GET", payload: dict[str, Any] | None = None):
            calls.append((url, method, payload))
            return {}

        # Empty input makes 0 API calls
        self.assertEqual(CADENCE_SNAPSHOT.fetch_review_stalls([], "tok", api_fn=fake_api), [])
        self.assertEqual(CADENCE_SNAPSHOT.fetch_review_stalls(["invalid-slug"], "tok", api_fn=fake_api), [])
        self.assertEqual(calls, [])

        # Non-empty list issues exactly 1 batched GraphQL call
        gql_response = {
            "data": {
                "r0": {
                    "nameWithOwner": "avd-ops/avd-ops",
                    "pullRequests": {
                        "nodes": [
                            {
                                "number": 10,
                                "title": "docs: no review yet",
                                "url": "https://github.com/avd-ops/avd-ops/pull/10",
                                "isDraft": False,
                                "author": {"login": "octocat"},
                                "autoMergeRequest": None,
                                "reviews": {"totalCount": 0},
                                "reviewThreads": {"totalCount": 0, "nodes": []},
                            },
                            {
                                "number": 11,
                                "title": "fix: clean reviewed pr",
                                "url": "https://github.com/avd-ops/avd-ops/pull/11",
                                "isDraft": False,
                                "author": {"login": "octocat"},
                                "autoMergeRequest": None,
                                "reviews": {"totalCount": 2},
                                "reviewThreads": {
                                    "totalCount": 1,
                                    "nodes": [{"isResolved": True}],
                                },
                            },
                            {
                                "number": 12,
                                "title": "feat: stalled on threads",
                                "url": "https://github.com/avd-ops/avd-ops/pull/12",
                                "isDraft": False,
                                "author": {"login": "octocat"},
                                "autoMergeRequest": None,
                                "reviews": {"totalCount": 1},
                                "reviewThreads": {
                                    "totalCount": 25,
                                    "nodes": [{"isResolved": False}, {"isResolved": True}],
                                },
                            },
                        ]
                    },
                },
                "r1": {
                    "nameWithOwner": "avd-ops/avd-swarm",
                    "pullRequests": {
                        "nodes": [
                            {
                                "number": 20,
                                "title": "chore(deps): auto-merge armed",
                                "url": "https://github.com/avd-ops/avd-swarm/pull/20",
                                "isDraft": False,
                                "author": {"login": "dependabot[bot]"},
                                "autoMergeRequest": {"enabledAt": "2026-12-28T01:00:00Z"},
                                "reviews": {"totalCount": 0},
                                "reviewThreads": {"totalCount": 0, "nodes": []},
                            }
                        ]
                    },
                },
            }
        }

        def fake_gql(url: str, token: str, method: str = "GET", payload: dict[str, Any] | None = None):
            calls.append((url, method, payload))
            return gql_response

        stalls = CADENCE_SNAPSHOT.fetch_review_stalls(
            ["avd-ops/avd-ops", "avd-ops/avd-swarm"],
            "tok",
            api_fn=fake_gql,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], "POST")
        req_payload = calls[0][2]
        assert req_payload is not None
        self.assertIn("r0: repository", req_payload["query"])
        self.assertIn("r1: repository", req_payload["query"])
        self.assertEqual(
            req_payload["variables"],
            {"o0": "avd-ops", "n0": "avd-ops", "o1": "avd-ops", "n1": "avd-swarm"},
        )

        self.assertEqual([(s["repo"], s["number"]) for s in stalls], [("avd-ops/avd-ops", 12), ("avd-ops/avd-swarm", 20)])
        self.assertEqual(stalls[0]["unresolvedThreads"], 1)
        self.assertTrue(stalls[0]["threadsTruncated"])
        self.assertFalse(stalls[0]["autoMerge"])
        self.assertTrue(stalls[1]["autoMerge"])
        self.assertEqual(stalls[1]["unresolvedThreads"], 0)

        md = CADENCE_SNAPSHOT.render_markdown(
            {
                "mode": "online",
                "localRepos": [],
                "trackingIssues": [],
                "reviewStalls": stalls,
                "sweep": None,
            }
        )
        self.assertIn("### Review / Auto-Merge Stalls", md)
        self.assertIn("#12 feat: stalled on threads", md)
        self.assertIn("1+ unresolved thread(s)", md)
        self.assertIn("#20 chore(deps): auto-merge armed", md)
        self.assertIn("auto-merge armed", md)


class WslRunnerDoctorTests(unittest.TestCase):
    def test_parse_wsl_conf(self):
        enabled = RUNNER_DOCTOR.parse_wsl_conf("[boot]\nsystemd=true\n[interop]\nappendWindowsPath=true\n")
        self.assertTrue(enabled["systemdEnabled"])
        self.assertTrue(enabled["appendWindowsPath"])

        disabled = RUNNER_DOCTOR.parse_wsl_conf("[boot]\nsystemd=false\n")
        self.assertFalse(disabled["systemdEnabled"])

        empty = RUNNER_DOCTOR.parse_wsl_conf("# comment only\n")
        self.assertFalse(empty["systemdEnabled"])

    def test_detect_admin_protection_warning_handles_utf16_nulls(self):
        plain = "Windows Admin Protection is enabled and your distributions may be registered under a different account."
        spaced = "\x00".join(plain)
        self.assertTrue(RUNNER_DOCTOR.detect_admin_protection_warning(plain))
        self.assertTrue(RUNNER_DOCTOR.detect_admin_protection_warning(spaced))
        self.assertFalse(RUNNER_DOCTOR.detect_admin_protection_warning("Ubuntu   Running   2"))

    def test_evaluate_runners_and_public_repo_block(self):
        healthy = RUNNER_DOCTOR.evaluate_runners(
            {"full_name": "example/private-repo", "private": True},
            [{"status": "online", "busy": False, "labels": [{"name": "self-hosted"}, {"name": "wsl"}]}],
            "wsl",
        )
        self.assertFalse(healthy["publicRepoRisk"])
        self.assertEqual(healthy["matchingOnline"], 1)
        self.assertEqual(healthy["issues"], [])

        mismatch = RUNNER_DOCTOR.evaluate_runners(
            {"full_name": "example/private-repo", "private": True},
            [{"status": "online", "busy": False, "labels": [{"name": "self-hosted"}]}],
            "wsl",
        )
        self.assertEqual(mismatch["matchingOnline"], 0)
        self.assertTrue(any("AVD_RUNNER" in i for i in mismatch["issues"]))

        public = RUNNER_DOCTOR.evaluate_runners(
            {"full_name": "example/public-repo", "private": False},
            [],
            None,
        )
        self.assertTrue(public["publicRepoRisk"])
        self.assertTrue(any("SECURITY BLOCK" in i for i in public["issues"]))

        self.assertTrue(
            any("REFUSED" in c for c in RUNNER_DOCTOR.build_recovery_commands("example/public-repo", "Ubuntu", "~/r", False))
        )
        self.assertTrue(
            any("registration-token" in c for c in RUNNER_DOCTOR.build_recovery_commands("example/private-repo", "Ubuntu", "~/r", True))
        )


class GhOrgAuditTests(unittest.TestCase):
    def test_audit_repo_workflows_static_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            wf = repo / ".github" / "workflows"
            wf.mkdir(parents=True)
            (wf / "ci.yml").write_text(
                "on: pull_request\njobs:\n  mac:\n    runs-on: macos-latest\n    steps:\n      - uses: actions/checkout@v4\n",
                encoding="utf-8",
            )
            (repo / "sbom.spdx.json").write_text("{}\n", encoding="utf-8")
            findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "sample-repo", "pre-beta")
            checks = {f["check"] for f in findings}
            self.assertIn("dependabot-config", checks)
            self.assertIn("unpinned-action", checks)
            self.assertIn("macos-pr-runner", checks)
            self.assertIn("sbom-sync-missing", checks)

    def test_pull_request_target_base_branch_auto_merge_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            wf = repo / ".github" / "workflows"
            wf.mkdir(parents=True)
            (repo / ".github" / "dependabot.yml").write_text("version: 2\nupdates: []\n", encoding="utf-8")
            (wf / "kb-auto-merge.yml").write_text(
                "on:\n  pull_request_target:\njobs:\n  am:\n    steps:\n"
                "      - uses: actions/checkout@" + "a" * 40 + "\n"
                "        with:\n          persist-credentials: false\n"
                "      - run: python3 scripts/kb/auto_merge.py\n"
                "        env:\n          HEAD: ${{ github.event.pull_request.head.sha }}\n",
                encoding="utf-8",
            )
            safe_findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "safe-repo", "pre-beta")
            self.assertNotIn("pull-request-target", {f["check"] for f in safe_findings})

            (wf / "unsafe-ref.yml").write_text(
                "on:\n  pull_request_target:\njobs:\n  am:\n    steps:\n"
                "      - uses: actions/checkout@" + "a" * 40 + "\n"
                "        with:\n          ref: ${{ github.event.pull_request.head.sha }}\n"
                "      - run: python3 scripts/kb/auto_merge.py\n",
                encoding="utf-8",
            )
            unsafe_findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "unsafe-repo", "pre-beta")
            prt_findings = [f for f in unsafe_findings if f["check"] == "pull-request-target"]
            self.assertEqual(len(prt_findings), 1)
            self.assertEqual(prt_findings[0]["severity"], "high")

            (wf / "unsafe-ref.yml").write_text(
                "on:\n  pull_request_target:\njobs:\n  other:\n    steps:\n"
                "      - uses: actions/checkout@" + "a" * 40 + "\n",
                encoding="utf-8",
            )
            generic_findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "generic-repo", "pre-beta")
            prt_generic = [f for f in generic_findings if f["check"] == "pull-request-target"]
            self.assertEqual(len(prt_generic), 1)
            self.assertEqual(prt_generic[0]["severity"], "high")

            (wf / "unsafe-ref.yml").write_text(
                "on:\n  pull_request_target:\njobs:\n  other:\n    # dependabot[bot] comment should not satisfy actor guard\n    steps:\n"
                "      - uses: actions/checkout@" + "a" * 40 + "\n",
                encoding="utf-8",
            )
            comment_findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "comment-repo", "pre-beta")
            prt_comment = [f for f in comment_findings if f["check"] == "pull-request-target"]
            self.assertEqual(len(prt_comment), 1)
            self.assertEqual(prt_comment[0]["severity"], "high")

    def test_macos_pr_runner_mixed_gated_and_ungated_sibling_jobs(self):
        sha = "a" * 40
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            wf = repo / ".github" / "workflows"
            wf.mkdir(parents=True)
            (repo / ".github" / "dependabot.yml").write_text("version: 2\nupdates: []\n", encoding="utf-8")

            (wf / "ci.yml").write_text(
                "on:\n  pull_request:\n  push:\n    branches: [main]\n    tags: ['v*']\n  workflow_dispatch:\n"
                "jobs:\n"
                "  deploy-pester:\n"
                "    strategy:\n      matrix:\n        os: [ubuntu-latest, windows-latest]\n"
                "    runs-on: ${{ matrix.os }}\n"
                f"    steps:\n      - uses: actions/checkout@{sha}\n"
                "  deploy-pester-macos:\n"
                "    if: github.event_name == 'workflow_dispatch' || (startsWith(github.ref, 'refs/tags/') && !startsWith(github.ref, 'refs/tags/platform-v'))\n"
                "    runs-on: macos-latest\n"
                f"    steps:\n      - uses: actions/checkout@{sha}\n",
                encoding="utf-8",
            )
            clean_findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "clean-repo", "pre-beta")
            self.assertEqual([f for f in clean_findings if f["check"] == "macos-pr-runner"], [])

            (wf / "ci.yml").write_text(
                "on: pull_request\n"
                "jobs:\n"
                "  mac_ok:\n"
                "    if: github.event_name == 'workflow_dispatch' || startsWith(github.ref, 'refs/tags/')\n"
                "    runs-on: macos-latest\n"
                f"    steps:\n      - uses: actions/checkout@{sha}\n"
                "  mac_bad:\n"
                "    runs-on: macos-latest\n"
                f"    steps:\n      - uses: actions/checkout@{sha}\n",
                encoding="utf-8",
            )
            mixed_findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "mixed-repo", "pre-beta")
            mac_findings = [f for f in mixed_findings if f["check"] == "macos-pr-runner"]
            self.assertEqual(len(mac_findings), 1)
            self.assertIn("mac_bad", mac_findings[0]["detail"])
            self.assertNotIn("mac_ok", mac_findings[0]["detail"])

    def test_workflow_parser_unavailable_and_parse_error_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            wf = repo / ".github" / "workflows"
            wf.mkdir(parents=True)
            (repo / ".github" / "dependabot.yml").write_text("version: 2\nupdates: []\n", encoding="utf-8")
            (wf / "a-anchor.yml").write_text(
                "on: pull_request\njobs:\n  build:\n    runs-on: &anchor ubuntu-latest\n    steps:\n      - run: echo hi\n",
                encoding="utf-8",
            )
            (wf / "b-bad.yml").write_text(
                "on: pull_request\njobs:\n  bad:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n",
                encoding="utf-8",
            )

            with mock.patch.object(GH_ORG_AUDIT, "_HYGIENE_SCRIPT", Path(tmp) / "missing_check_hygiene.py"), \
                 mock.patch.dict(GH_ORG_AUDIT._HYGIENE_MOD_CACHE, {}, clear=True):
                unavailable = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "ext-repo", "pre-beta")
            unavail_checks = [f for f in unavailable if f["check"] == "workflow-parser-unavailable"]
            self.assertEqual(len(unavail_checks), 2)
            self.assertTrue(all(f["severity"] == "warn" for f in unavail_checks))

            parsed = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "parse-repo", "pre-beta")
            parse_errs = [f for f in parsed if f["check"] == "workflow-parse-error"]
            unpinned = [f for f in parsed if f["check"] == "unpinned-action"]
            self.assertEqual(len(parse_errs), 1)
            self.assertIn("a-anchor.yml", parse_errs[0]["detail"])
            self.assertEqual(len(unpinned), 1)
            self.assertIn("b-bad.yml", unpinned[0]["detail"])

    def test_audit_repo_governance_online_mocked(self):
        import urllib.error

        def fake_api(path: str, _token: str):
            if path == "/repos/org/demo":
                return {"private": False, "delete_branch_on_merge": False, "security_and_analysis": {"secret_scanning_push_protection": {"status": "disabled"}}}
            if path == "/repos/org/demo/rulesets":
                return [{"target": "branch", "enforcement": "active"}]
            if path.startswith("/repos/org/demo/labels"):
                return [{"name": "bug"}]
            if path.startswith("/repos/org/demo/pulls"):
                return [{"number": 12, "user": {"login": "dependabot[bot]"}, "head": {"sha": "a" * 40}}]
            if "check-runs" in path:
                return {"check_runs": [{"name": "gates / npm, pip & SBOM audits", "conclusion": "failure"}]}
            raise urllib.error.HTTPError(path, 404, "not found", {}, None)

        findings = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=fake_api)
        checks = {f["check"] for f in findings}
        self.assertIn("delete-branch-on-merge", checks)
        self.assertIn("push-protection", checks)
        self.assertIn("tag-ruleset", checks)
        self.assertIn("labels", checks)
        self.assertIn("dependabot-failing", checks)

        def forbidden_api(path: str, _token: str):
            if path == "/repos/org/demo":
                return {"private": True, "delete_branch_on_merge": True}
            raise urllib.error.HTTPError(path, 403, "forbidden", {}, None)

        priv_findings = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=forbidden_api)
        self.assertTrue(any(f["check"] == "rulesets-access" for f in priv_findings))

    def test_pull_request_target_dependabot_conjunctive_guard_validation(self):
        sha = "a" * 40
        valid_if = (
            "github.actor == 'dependabot[bot]' && "
            "github.event.pull_request.user.login == 'dependabot[bot]' && "
            "github.event.pull_request.head.repo.full_name == github.repository"
        )

        def _write_prt_repo(
            root: Path,
            *,
            top_perms: str | None = "permissions: {}",
            if_expr: str | None = valid_if,
            checkout_ref: str | None = None,
        ) -> Path:
            wf = root / ".github" / "workflows"
            wf.mkdir(parents=True, exist_ok=True)
            (root / ".github" / "dependabot.yml").write_text("version: 2\nupdates: []\n", encoding="utf-8")
            lines = ["on:", "  pull_request_target:"]
            if top_perms is not None:
                lines.append(top_perms)
            lines.extend(["jobs:", "  am:"])
            if if_expr is not None:
                lines.append(f"    if: {if_expr}")
            lines.extend(["    steps:", f"      - uses: actions/checkout@{sha}"])
            if checkout_ref is not None:
                lines.append("        with:")
                lines.append(f"          ref: {checkout_ref}")
            else:
                lines.extend(["        with:", "          persist-credentials: false"])
            wf_file = wf / "dependabot.yml"
            wf_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return wf_file

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "valid"
            wf_file = _write_prt_repo(repo)
            findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, "valid-repo", "pre-beta")
            self.assertNotIn("pull-request-target", {f["check"] for f in findings})
            parsed = CHECK_HYGIENE.parse_workflow_yaml(wf_file.read_text(encoding="utf-8"))
            self.assertTrue(
                GH_ORG_AUDIT._is_safe_pull_request_target_job(
                    parsed.jobs["am"], top_permissions=parsed.top_permissions
                )
            )
            # Backward-compatible default top_permissions=None fails closed for Dependabot jobs
            self.assertFalse(GH_ORG_AUDIT._is_safe_pull_request_target_job(parsed.jobs["am"]))

        bad_cases: list[tuple[str, str | None, str | None, str | None]] = [
            (
                "or-bypass-grouped-left",
                "permissions: {}",
                "(github.actor == 'dependabot[bot]' && github.event.pull_request.user.login == 'dependabot[bot]') || github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            (
                "or-bypass-grouped-right",
                "permissions: {}",
                "github.actor == 'dependabot[bot]' || (github.event.pull_request.user.login == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository)",
                None,
            ),
            (
                "or-bypass-all-three",
                "permissions: {}",
                "github.actor == 'dependabot[bot]' || github.event.pull_request.user.login == 'dependabot[bot]' || github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            ("missing-top-permissions", None, valid_if, None),
            ("nonempty-top-permissions-scalar", "permissions: read-all", valid_if, None),
            ("nonempty-top-permissions-map", "permissions:\n  contents: read", valid_if, None),
            (
                "negated-bang-expr",
                "permissions: {}",
                "!(github.actor == 'dependabot[bot]') && github.event.pull_request.user.login == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            (
                "not-equal-actor",
                "permissions: {}",
                "github.actor != 'dependabot[bot]' && github.event.pull_request.user.login == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            (
                "not-equal-pr-user",
                "permissions: {}",
                "github.actor == 'dependabot[bot]' && github.event.pull_request.user.login != 'other' && github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            (
                "missing-actor-guard",
                "permissions: {}",
                "github.event.pull_request.user.login == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            (
                "missing-pr-user-guard",
                "permissions: {}",
                "github.actor == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository",
                None,
            ),
            (
                "missing-same-repo-guard",
                "permissions: {}",
                "github.actor == 'dependabot[bot]' && github.event.pull_request.user.login == 'dependabot[bot]'",
                None,
            ),
            (
                "pr-head-sha-checkout",
                "permissions: {}",
                valid_if,
                "${{ github.event.pull_request.head.sha }}",
            ),
            (
                "pr-head-ref-checkout",
                "permissions: {}",
                valid_if,
                "${{ github.event.pull_request.head.ref }}",
            ),
        ]

        for label, top_perms, if_expr, checkout_ref in bad_cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / label
                wf_file = _write_prt_repo(
                    repo, top_perms=top_perms, if_expr=if_expr, checkout_ref=checkout_ref
                )
                findings = GH_ORG_AUDIT.audit_repo_workflows_static(repo, f"bad-{label}", "pre-beta")
                prt_findings = [f for f in findings if f["check"] == "pull-request-target"]
                self.assertEqual(len(prt_findings), 1, f"expected pull-request-target finding for {label}")
                self.assertEqual(prt_findings[0]["severity"], "high")
                parsed = CHECK_HYGIENE.parse_workflow_yaml(wf_file.read_text(encoding="utf-8"))
                self.assertFalse(
                    GH_ORG_AUDIT._is_safe_pull_request_target_job(
                        parsed.jobs["am"], top_permissions=parsed.top_permissions
                    ),
                    f"expected _is_safe_pull_request_target_job False for {label}",
                )

    def test_audit_repo_governance_online_ruleset_deep_inspection(self):
        import urllib.error

        def _base_api(ruleset_list: list[dict[str, Any]], ruleset_details: dict[int, Any] | None = None, *, private: bool = False):
            details = ruleset_details or {}
            called_paths: list[str] = []

            def _api(path: str, _token: str):
                called_paths.append(path)
                if path == "/repos/org/demo":
                    return {
                        "private": private,
                        "delete_branch_on_merge": True,
                        "security_and_analysis": {"secret_scanning_push_protection": {"status": "enabled"}},
                    }
                if path == "/repos/org/demo/rulesets":
                    return ruleset_list
                for rsid, payload in details.items():
                    if path == f"/repos/org/demo/rulesets/{rsid}":
                        if isinstance(payload, Exception):
                            raise payload
                        return payload
                if path.startswith("/repos/org/demo/labels"):
                    return [{"name": "no-kb"}, {"name": "handoff"}]
                if path.startswith("/repos/org/demo/pulls"):
                    return []
                raise urllib.error.HTTPError(path, 404, "not found", {}, None)

            return _api, called_paths

        # 1. Inline rules: bypass_mode != 'pull_request', unattributed=False, thread=False, approvals=0, missing gitleaks & privacy
        api_inline, _ = _base_api(
            [
                {
                    "id": 10,
                    "name": "default",
                    "target": "branch",
                    "enforcement": "active",
                    "bypass_actors": [{"actor_id": 1, "bypass_mode": "always"}],
                    "rules": [
                        {
                            "type": "pull_request",
                            "parameters": {
                                "require_extra_approval_for_unattributed_changes": False,
                                "required_review_thread_resolution": False,
                                "required_approving_review_count": 0,
                            },
                        },
                        {
                            "type": "required_status_checks",
                            "parameters": {"required_status_checks": [{"context": "test"}]},
                        },
                    ],
                },
                {"id": 11, "name": "tags", "target": "tag", "enforcement": "active"},
            ]
        )
        findings_inline = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_inline)
        by_check = {f["check"]: f for f in findings_inline}
        self.assertEqual(by_check["ruleset-bypass"]["severity"], "warn")
        self.assertEqual(by_check["ruleset-unattributed-changes"]["severity"], "warn")
        self.assertEqual(by_check["ruleset-thread-resolution"]["severity"], "info")
        self.assertEqual(by_check["ruleset-approving-reviews"]["severity"], "info")
        self.assertEqual(by_check["ruleset-required-checks"]["severity"], "warn")
        self.assertIn("gitleaks", by_check["ruleset-required-checks"]["detail"])
        self.assertIn("privacy", by_check["ruleset-required-checks"]["detail"])

        # 2. Fallback /repos/{repo}/rulesets/{id}: pull_request-only bypass => info; all strict params + both checks => zero warnings
        api_fallback_clean, calls_clean = _base_api(
            [
                {"id": 42, "name": "default", "target": "branch", "enforcement": "active"},
                {"id": 43, "name": "tags", "target": "tag", "enforcement": "active"},
            ],
            {
                42: {
                    "id": 42,
                    "name": "default",
                    "target": "branch",
                    "enforcement": "active",
                    "bypass_actors": [{"actor_id": 5, "bypass_mode": "pull_request"}],
                    "rules": [
                        {
                            "type": "pull_request",
                            "parameters": {
                                "require_extra_approval_for_unattributed_changes": True,
                                "required_review_thread_resolution": True,
                                "required_approving_review_count": 1,
                            },
                        },
                        {
                            "type": "required_status_checks",
                            "parameters": {
                                "required_status_checks": [
                                    {"context": "secrets / gitleaks"},
                                    {"context": "privacy"},
                                ]
                            },
                        },
                    ],
                }
            },
        )
        findings_clean = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_fallback_clean)
        self.assertIn("/repos/org/demo/rulesets/42", calls_clean)
        self.assertEqual([f for f in findings_clean if f["severity"] in {"warn", "high"}], [])
        bypass_info = [f for f in findings_clean if f["check"] == "ruleset-bypass"]
        self.assertEqual(len(bypass_info), 1)
        self.assertEqual(bypass_info[0]["severity"], "info")
        self.assertNotIn("ruleset-required-checks", {f["check"] for f in findings_clean})

        # 3. Missing only one of gitleaks / privacy still warns for the missing check
        api_partial, _ = _base_api(
            [
                {
                    "id": 50,
                    "name": "default",
                    "target": "branch",
                    "enforcement": "active",
                    "rules": [
                        {
                            "type": "required_status_checks",
                            "parameters": {"required_status_checks": [{"context": "gitleaks"}]},
                        }
                    ],
                },
                {"id": 51, "name": "tags", "target": "tag", "enforcement": "active"},
            ]
        )
        findings_partial = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_partial)
        req_chk = [f for f in findings_partial if f["check"] == "ruleset-required-checks"]
        self.assertEqual(len(req_chk), 1)
        self.assertIn("privacy", req_chk[0]["detail"])
        self.assertNotIn("gitleaks", req_chk[0]["detail"])

        # 4. Graceful HTTPError (403 and 404) on /rulesets/{id} fallback
        for code in (403, 404):
            with self.subTest(http_code=code):
                err = urllib.error.HTTPError("/repos/org/demo/rulesets/99", code, "err", {}, None)
                api_err, err_calls = _base_api(
                    [
                        {
                            "id": 99,
                            "name": "default",
                            "target": "branch",
                            "enforcement": "active",
                            "bypass_actors": [{"actor_id": 2, "bypass_mode": "always"}],
                        },
                        {"id": 100, "name": "tags", "target": "tag", "enforcement": "active"},
                    ],
                    {99: err},
                )
                findings_err = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_err)
                self.assertIn("/repos/org/demo/rulesets/99", err_calls)
                self.assertTrue(any(f["check"] == "ruleset-bypass" and f["severity"] == "warn" for f in findings_err))
                self.assertNotIn("ruleset-required-checks", {f["check"] for f in findings_err})

    def test_audit_repo_governance_online_pvr_dismiss_and_tag_creation(self):
        import urllib.error

        def _make_api(
            pvr_response: Any,
            *,
            dismiss_stale: bool | None = None,
            tag_ruleset_list: list[dict[str, Any]] | None = None,
            tag_ruleset_details: dict[int, Any] | None = None,
        ):
            t_details = tag_ruleset_details or {}
            called: list[str] = []

            def _api(path: str, _token: str):
                called.append(path)
                if path == "/repos/org/demo":
                    return {
                        "private": False,
                        "delete_branch_on_merge": True,
                        "security_and_analysis": {"secret_scanning_push_protection": {"status": "enabled"}},
                    }
                if path == "/repos/org/demo/private-vulnerability-reporting":
                    if isinstance(pvr_response, Exception):
                        raise pvr_response
                    return pvr_response
                if path == "/repos/org/demo/rulesets":
                    pr_params: dict[str, Any] = {}
                    if dismiss_stale is not None:
                        pr_params["dismiss_stale_reviews_on_push"] = dismiss_stale
                    rs: list[dict[str, Any]] = [
                        {
                            "id": 1,
                            "name": "default",
                            "target": "branch",
                            "enforcement": "active",
                            "rules": [
                                {"type": "pull_request", "parameters": pr_params},
                                {
                                    "type": "required_status_checks",
                                    "parameters": {
                                        "required_status_checks": [
                                            {"context": "gitleaks"},
                                            {"context": "privacy"},
                                        ]
                                    },
                                },
                            ],
                        }
                    ]
                    if tag_ruleset_list is not None:
                        rs.extend(tag_ruleset_list)
                    else:
                        rs.append({"id": 2, "name": "tags", "target": "tag", "enforcement": "active"})
                    return rs
                for rsid, payload in t_details.items():
                    if path == f"/repos/org/demo/rulesets/{rsid}":
                        if isinstance(payload, Exception):
                            raise payload
                        return payload
                if path.startswith("/repos/org/demo/labels"):
                    return [{"name": "no-kb"}, {"name": "handoff"}]
                if path.startswith("/repos/org/demo/pulls"):
                    return []
                raise urllib.error.HTTPError(path, 404, "not found", {}, None)

            return _api, called

        # PVR disabled => warn; dismiss_stale_reviews_on_push=False => info; tag ruleset missing creation => info (via /rulesets/{id})
        api_warn, calls_warn = _make_api(
            {"enabled": False},
            dismiss_stale=False,
            tag_ruleset_list=[{"id": 77, "name": "component-tags", "target": "tag", "enforcement": "active"}],
            tag_ruleset_details={
                77: {
                    "id": 77,
                    "name": "component-tags",
                    "target": "tag",
                    "enforcement": "active",
                    "rules": [{"type": "deletion"}, {"type": "update"}],
                }
            },
        )
        findings_warn = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_warn)
        self.assertIn("/repos/org/demo/rulesets/77", calls_warn)
        by_check = {f["check"]: f for f in findings_warn}
        self.assertEqual(by_check["private-vulnerability-reporting"]["severity"], "warn")
        self.assertEqual(by_check["ruleset-dismiss-stale-reviews"]["severity"], "info")
        self.assertEqual(by_check["tag-ruleset-creation"]["severity"], "info")

        # PVR enabled + tag ruleset with creation => clean
        api_ok, _ = _make_api(
            {"enabled": True},
            dismiss_stale=True,
            tag_ruleset_list=[
                {
                    "id": 78,
                    "name": "release-tags",
                    "target": "tag",
                    "enforcement": "active",
                    "rules": [{"type": "creation"}, {"type": "update"}, {"type": "deletion"}],
                }
            ],
        )
        findings_ok = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_ok)
        self.assertEqual(findings_ok, [])

        # PVR 404 => ignored gracefully
        api_404, _ = _make_api(
            urllib.error.HTTPError("/repos/org/demo/private-vulnerability-reporting", 404, "not found", {}, None)
        )
        findings_404 = GH_ORG_AUDIT.audit_repo_governance_online("org/demo", "main", "tok", api_fn=api_404)
        self.assertNotIn("private-vulnerability-reporting", {f["check"] for f in findings_404})

    def test_audit_org_actions_permissions(self):
        import urllib.error

        # False => info
        f_false = GH_ORG_AUDIT.audit_org_actions_permissions(
            "avd-ops", "tok", api_fn=lambda _p, _t: {"sha_pinning_required": False}
        )
        self.assertEqual(len(f_false), 1)
        self.assertEqual(f_false[0]["check"], "org-sha-pinning")
        self.assertEqual(f_false[0]["severity"], "info")

        # True => clean
        f_true = GH_ORG_AUDIT.audit_org_actions_permissions(
            "avd-ops", "tok", api_fn=lambda _p, _t: {"sha_pinning_required": True}
        )
        self.assertEqual(f_true, [])

        # 403 => ignored
        def _deny(path: str, _t: str):
            raise urllib.error.HTTPError(path, 403, "forbidden", {}, None)

        self.assertEqual(GH_ORG_AUDIT.audit_org_actions_permissions("avd-ops", "tok", api_fn=_deny), [])

    def test_audit_repo_governance_online_r8_prefixes_pvr_error_and_startup_streak(self):
        import urllib.error

        def _make_api(repo_full: str, tag_includes: list[str], pvr_error_code: int | None, runs: list[dict[str, Any]]):
            def _api(path: str, _token: str):
                if path == f"/repos/{repo_full}":
                    return {
                        "private": False,
                        "delete_branch_on_merge": True,
                        "security_and_analysis": {"secret_scanning_push_protection": {"status": "enabled"}},
                    }
                if path == f"/repos/{repo_full}/private-vulnerability-reporting":
                    if pvr_error_code is not None:
                        raise urllib.error.HTTPError(path, pvr_error_code, "err", {}, None)
                    return {"enabled": True}
                if path == f"/repos/{repo_full}/rulesets":
                    return [
                        {
                            "id": 1,
                            "name": "default",
                            "target": "branch",
                            "enforcement": "active",
                            "rules": [
                                {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "gitleaks"}, {"context": "privacy"}]}}
                            ],
                        },
                        {
                            "id": 2,
                            "name": "tags",
                            "target": "tag",
                            "enforcement": "active",
                            "rules": [{"type": "creation"}],
                            "conditions": {"ref_name": {"include": tag_includes, "exclude": []}},
                        },
                    ]
                if path.startswith(f"/repos/{repo_full}/labels"):
                    return [{"name": "no-kb"}, {"name": "handoff"}]
                if path.startswith(f"/repos/{repo_full}/pulls"):
                    return []
                if path.startswith(f"/repos/{repo_full}/actions/runs"):
                    return {"workflow_runs": runs}
                raise urllib.error.HTTPError(path, 404, "not found", {}, None)

            return _api

        # avd-ops covering only v* warns on platform-v*, pe-v*, ds-v*; PVR 500 emits info; 3 startup_failure emits high
        f_bad = GH_ORG_AUDIT.audit_repo_governance_online(
            "avd-ops/avd-ops",
            "main",
            "tok",
            api_fn=_make_api(
                "avd-ops/avd-ops",
                ["refs/tags/v*"],
                500,
                [
                    {"path": ".github/workflows/guard.yml", "conclusion": "startup_failure"},
                    {"path": ".github/workflows/guard.yml", "conclusion": "startup_failure"},
                    {"path": ".github/workflows/guard.yml", "conclusion": "startup_failure"},
                ],
            ),
        )
        by_check = {f["check"]: f for f in f_bad}
        self.assertEqual(by_check["tag-ruleset-prefixes"]["severity"], "warn")
        self.assertIn("platform-v*", by_check["tag-ruleset-prefixes"]["detail"])
        self.assertEqual(by_check["private-vulnerability-reporting-access"]["severity"], "info")
        self.assertIn("500", by_check["private-vulnerability-reporting-access"]["detail"])
        self.assertEqual(by_check["workflow-startup-failure-streak"]["severity"], "high")
        self.assertIn("3 consecutive", by_check["workflow-startup-failure-streak"]["detail"])

        # avd-ops covering all 3 prefixes + recovery success run clears both findings
        f_ok = GH_ORG_AUDIT.audit_repo_governance_online(
            "avd-ops/avd-ops",
            "main",
            "tok",
            api_fn=_make_api(
                "avd-ops/avd-ops",
                ["refs/tags/platform-v*", "refs/tags/pe-v*", "refs/tags/ds-v*"],
                None,
                [
                    {"path": ".github/workflows/guard.yml", "conclusion": "success"},
                    {"path": ".github/workflows/guard.yml", "conclusion": "startup_failure"},
                    {"path": ".github/workflows/guard.yml", "conclusion": "startup_failure"},
                    {"path": ".github/workflows/guard.yml", "conclusion": "startup_failure"},
                ],
            ),
        )
        self.assertEqual(f_ok, [])

        # avd-toolkit wildcard component prefix passes
        f_tk = GH_ORG_AUDIT.audit_repo_governance_online(
            "avd-ops/avd-toolkit",
            "main",
            "tok",
            api_fn=_make_api("avd-ops/avd-toolkit", ["refs/tags/*/v*"], None, []),
        )
        self.assertEqual(f_tk, [])

        # avd-ops active tag ruleset with empty ref_name.include flags all expected prefixes
        f_empty = GH_ORG_AUDIT.audit_repo_governance_online(
            "avd-ops/avd-ops",
            "main",
            "tok",
            api_fn=_make_api("avd-ops/avd-ops", [], None, []),
        )
        by_empty = {f["check"]: f for f in f_empty}
        self.assertEqual(by_empty["tag-ruleset-prefixes"]["severity"], "warn")
        for expected in ("platform-v*", "pe-v*", "ds-v*"):
            self.assertIn(expected, by_empty["tag-ruleset-prefixes"]["detail"])


class HardenedWorkflowStructureTests(unittest.TestCase):
    def test_dependabot_auto_merge_workflow_retired(self):
        wf_path = ROOT / ".github" / "workflows" / "dependabot-auto-merge.yml"
        self.assertFalse(
            wf_path.exists(),
            "dependabot-auto-merge.yml must remain retired (owner merges all PRs)",
        )
        findings = GH_ORG_AUDIT.audit_repo_workflows_static(ROOT, "avd-ops", "proven")
        self.assertEqual(findings, [], f"unexpected audit findings: {findings}")

    def test_issue_guard_and_pr_text_guard_workflows_hardened(self):
        wf_dir = ROOT / ".github" / "workflows"
        expected_files = (
            "issue-guard.yml",
            "pr-text-guard.yml",
            "reusable-issue-guard.yml",
            "reusable-pr-text-guard.yml",
        )
        parsed = {}
        texts = {}
        for name in expected_files:
            wf_path = wf_dir / name
            self.assertTrue(wf_path.is_file(), f"{name} must exist")
            text = wf_path.read_text(encoding="utf-8")
            texts[name] = text
            wf = CHECK_HYGIENE.parse_workflow_yaml(text)
            self.assertIsNotNone(wf.top_permissions, f"{name}: missing top-level permissions")
            assert wf.top_permissions is not None
            self.assertTrue(wf.top_permissions.is_empty, f"{name}: top-level permissions must be {{}}")
            parsed[name] = wf

        ig = parsed["issue-guard.yml"]
        self.assertIn("issues", ig.triggers)
        self.assertIn("issue_comment", ig.triggers)
        self.assertNotIn("pull_request", ig.triggers)
        self.assertEqual(set(ig.jobs), {"guard-issues"})
        ig_job = ig.jobs["guard-issues"]
        self.assertEqual(
            [ref for ref, _ in ig_job.uses_refs],
            ["./.github/workflows/reusable-issue-guard.yml"],
        )
        self.assertIsNotNone(ig_job.permissions)
        assert ig_job.permissions is not None
        self.assertEqual(ig_job.permissions.scopes, {"contents": "read", "issues": "write"})
        self.assertRegex(
            texts["issue-guard.yml"],
            r"use-local-tools:\s*true\b",
            "issue-guard.yml must set use-local-tools: true on default-branch issue events",
        )

        pt = parsed["pr-text-guard.yml"]
        self.assertIn("pull_request", pt.triggers)
        self.assertNotIn("issues", pt.triggers)
        self.assertNotIn("issue_comment", pt.triggers)
        self.assertEqual(set(pt.jobs), {"guard-pr-text"})
        pt_job = pt.jobs["guard-pr-text"]
        self.assertEqual(
            [ref for ref, _ in pt_job.uses_refs],
            ["./.github/workflows/reusable-pr-text-guard.yml"],
        )
        self.assertIsNotNone(pt_job.permissions)
        assert pt_job.permissions is not None
        self.assertEqual(pt_job.permissions.scopes, {"contents": "read"})
        self.assertNotIn("issues", pt_job.permissions.scopes)

        rig = parsed["reusable-issue-guard.yml"]
        self.assertEqual(set(rig.jobs), {"issue-guard"})
        rig_job = rig.jobs["issue-guard"]
        self.assertIsNotNone(rig_job.permissions)
        assert rig_job.permissions is not None
        self.assertEqual(rig_job.permissions.scopes, {"contents": "read", "issues": "write"})
        self.assertNotIn(
            "ref: ${{ inputs.tools-ref }}",
            texts["reusable-issue-guard.yml"],
            "reusable-issue-guard.yml must not pass dynamic inputs.tools-ref to actions/checkout (CodeQL actions/untrusted-checkout/high)",
        )
        self.assertRegex(
            texts["reusable-issue-guard.yml"],
            r"ref:\s*'[0-9a-f]{40}'",
            "reusable-issue-guard.yml must pin remote checkout ref to a literal 40-char SHA",
        )

        rpt = parsed["reusable-pr-text-guard.yml"]
        self.assertEqual(set(rpt.jobs), {"pr-text-leak-check"})
        rpt_job = rpt.jobs["pr-text-leak-check"]
        self.assertIsNotNone(rpt_job.permissions)
        assert rpt_job.permissions is not None
        self.assertEqual(rpt_job.permissions.scopes, {"contents": "read"})
        self.assertNotIn("issues", rpt_job.permissions.scopes)

        for name, job in (
            ("reusable-issue-guard.yml", rig_job),
            ("reusable-pr-text-guard.yml", rpt_job),
        ):
            text = texts[name]
            self.assertEqual(len(job.checkouts), 2, f"{name}: must have local + remote checkout steps")
            for co in job.checkouts:
                self.assertEqual(co.persist_credentials, "false", f"{name}: persist-credentials must be false")
            self.assertIn("if: ${{ inputs.use-local-tools }}", text)
            self.assertIn("if: ${{ !inputs.use-local-tools }}", text)
            self.assertEqual(
                len(re.findall(r"sparse-checkout-cone-mode:\s*false", text)),
                2,
                f"{name}: both sparse-checkout steps must set sparse-checkout-cone-mode: false",
            )
            for target, _ in job.uses_refs:
                if not target.startswith("./"):
                    self.assertRegex(target, r"^[^@]+@[0-9a-f]{40}$", f"{name}: unpinned action: {target}")
                    self.assertRegex(
                        text,
                        re.escape(target) + r"\s+#\s*v\d+",
                        f"{name}: missing version comment for {target}",
                    )
            run_blob = "\n".join(step.run_text or "" for step in job.steps)
            self.assertNotIn("${{", run_blob, f"{name}: must not interpolate expressions in run:")
            self.assertIn('python3 "$script_path"', run_blob, f"{name}: must invoke selected script_path")

    def test_blog_digest_workflow_hardened(self):
        wf_path = ROOT / ".github" / "workflows" / "blog-digest.yml"
        self.assertTrue(wf_path.is_file(), "blog-digest.yml must exist")
        text = wf_path.read_text(encoding="utf-8")
        wf = CHECK_HYGIENE.parse_workflow_yaml(text)

        self.assertIsNotNone(wf.top_permissions)
        assert wf.top_permissions is not None
        self.assertTrue(wf.top_permissions.is_empty, "top-level permissions must be {}")

        self.assertIn("draft", wf.jobs)
        job = wf.jobs["draft"]
        self.assertTrue(job.checkouts, "blog-digest.yml must checkout the repository")
        for co in job.checkouts:
            self.assertEqual(co.persist_credentials, "false", "actions/checkout must set persist-credentials: false")

        self.assertTrue(job.uses_refs)
        for target, _ in job.uses_refs:
            if not target.startswith("./"):
                self.assertRegex(target, r"^[^@]+@[0-9a-f]{40}$", f"unpinned action: {target}")
                self.assertRegex(
                    text,
                    re.escape(target) + r"\s+#\s*v\d+",
                    f"missing version comment for {target}",
                )

        # Must scope repository via GITHUB_REPOSITORY#*/ rather than github.event.repository.name (unavailable on schedule)
        self.assertIn("${GITHUB_REPOSITORY#*/}", text)
        self.assertNotIn("github.event.repository.name", text)
        self.assertIn("steps.creds.outputs.repo_name", text)
        self.assertIn("RELEASE_APP_ID", text)
        self.assertIn("RELEASE_APP_PRIVATE_KEY", text)
        self.assertIn("permission-contents: write", text)
        self.assertIn("permission-metadata: read", text)
        self.assertIn("permission-pull-requests: write", text)
        self.assertNotIn("permission-issues:", text)
        self.assertIn("git ls-remote --heads", text)
        self.assertIn("--force-with-lease=refs/heads/${BRANCH}:${REMOTE_SHA}", text)

        findings = GH_ORG_AUDIT.audit_repo_workflows_static(ROOT, "avd-ops", "proven")
        bd_findings = [f for f in findings if "blog-digest.yml" in f.get("detail", "")]
        self.assertEqual(bd_findings, [], f"unexpected audit findings: {bd_findings}")

    def test_cut_release_board_sync_and_secrets_workflows_hardened(self):
        wf_dir = ROOT / ".github" / "workflows"

        def _load_wf(name: str):
            text = (wf_dir / name).read_text(encoding="utf-8")
            wf = CHECK_HYGIENE.parse_workflow_yaml(text)
            self.assertIsNotNone(wf.top_permissions, f"{name}: missing top-level permissions")
            assert wf.top_permissions is not None
            self.assertTrue(wf.top_permissions.is_empty, f"{name}: top-level permissions must be {{}}")
            return text, wf

        # cut-release.yml: split dry-run-read/tag-only token vs avd-ops-only BOM PR token
        cr_text, cr_wf = _load_wf("cut-release.yml")
        cr_job = cr_wf.jobs["cut"]
        self.assertIsNotNone(cr_job.permissions)
        assert cr_job.permissions is not None
        self.assertEqual(cr_job.permissions.scopes, {"contents": "read"})
        for target, _ in cr_job.uses_refs:
            if not target.startswith("./"):
                self.assertRegex(target, r"^[^@]+@[0-9a-f]{40}$", f"cut-release.yml: unpinned action: {target}")
                self.assertRegex(
                    cr_text,
                    re.compile(re.escape(target) + r"[ \t]+#[ \t]*v\d+\.\d+\.\d+[ \t]*$", re.MULTILINE),
                    f"cut-release.yml: missing clean version comment for {target}",
                )
        cr_tag_match = re.search(
            r"- name: Mint avd-ops-release App token \(tag\)(.*?)(?=\n      - name:|\Z)",
            cr_text,
            re.DOTALL,
        )
        self.assertIsNotNone(cr_tag_match, "cut-release.yml must have tag App token mint step")
        cr_tag_block = cr_tag_match.group(1)
        self.assertIn("repositories: 'avd-inspect,avd-toolkit,avd-ops'", cr_tag_block)
        self.assertIn("permission-contents: ${{ inputs.dry_run && 'read' || 'write' }}", cr_tag_block)
        self.assertIn("permission-metadata: read", cr_tag_block)
        self.assertNotIn("permission-pull-requests:", cr_tag_block)
        cr_bom_match = re.search(
            r"- name: Mint avd-ops-release App token \(BOM PR\)(.*?)(?=\n      - name:|\Z)",
            cr_text,
            re.DOTALL,
        )
        self.assertIsNotNone(cr_bom_match, "cut-release.yml must have BOM PR App token mint step")
        cr_bom_block = cr_bom_match.group(1)
        self.assertIn("id: bom_app", cr_bom_block)
        self.assertIn("repositories: avd-ops", cr_bom_block)
        self.assertIn("permission-contents: write", cr_bom_block)
        self.assertIn("permission-metadata: read", cr_bom_block)
        self.assertIn("permission-pull-requests: write", cr_bom_block)
        self.assertIn("BOM_PR_TOKEN: ${{ steps.bom_app.outputs.token }}", cr_text)
        self.assertIn('REMOTE_URL="https://x-access-token:${BOM_PR_TOKEN}@github.com/${{ github.repository }}.git"', cr_text)
        self.assertIn('export GH_TOKEN="$BOM_PR_TOKEN"', cr_text)

        # board-sync.yml: clean version comment, repos lockstep with scripts/board/repos.txt, minimal permissions
        bs_text, bs_wf = _load_wf("board-sync.yml")
        bs_job = bs_wf.jobs["sync"]
        self.assertIsNotNone(bs_job.permissions)
        assert bs_job.permissions is not None
        self.assertEqual(bs_job.permissions.scopes, {"contents": "read"})
        self.assertRegex(
            bs_text,
            r"actions/create-github-app-token@[0-9a-f]{40} # v2\.2\.2\r?\n",
            "board-sync.yml must have clean trailing '# v2.2.2' comment",
        )
        repos_txt_entries = [
            line.strip().removeprefix("avd-ops/")
            for line in (ROOT / "scripts" / "board" / "repos.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        bs_repos_match = re.search(r"^\s*repositories:\s*['\"]?([^'\"\r\n]+)['\"]?\s*$", bs_text, re.MULTILINE)
        self.assertIsNotNone(bs_repos_match, "board-sync.yml must explicitly scope repositories:")
        bs_repos = [r.strip() for r in bs_repos_match.group(1).split(",") if r.strip()]
        self.assertEqual(bs_repos, repos_txt_entries, "board-sync.yml repositories: must match scripts/board/repos.txt")
        self.assertIn("permission-issues: read", bs_text)
        self.assertIn("permission-metadata: read", bs_text)
        self.assertIn("permission-organization-projects: write", bs_text)
        self.assertIn("permission-pull-requests: read", bs_text)
        self.assertNotIn("permission-contents:", bs_text)

        # secrets.yml: top-level {}, job contents: read, gitleaks pinned by sha256 digest
        sec_text, sec_wf = _load_wf("secrets.yml")
        sec_job = sec_wf.jobs["gitleaks"]
        self.assertIsNotNone(sec_job.permissions)
        assert sec_job.permissions is not None
        self.assertEqual(sec_job.permissions.scopes, {"contents": "read"})
        self.assertRegex(
            sec_text,
            r"zricethezav/gitleaks:v8\.28\.0@sha256:[0-9a-f]{64}",
            "secrets.yml must pin zricethezav/gitleaks:v8.28.0 by @sha256 digest",
        )

        self.assertEqual(GH_ORG_AUDIT.audit_repo_workflows_static(ROOT, "avd-ops", "proven"), [])

    def test_slice2b_ci_hash_pins_and_workflow_hygiene(self):
        # 1. Every hash-locked requirements file must carry --hash=sha256: for every pinned package
        for rel in (
            "scripts/kb/requirements.txt",
            "migration-factory/requirements-dev.txt",
            "scripts/ops/requirements-dev-pip-audit.txt",
        ):
            req_path = ROOT / rel
            self.assertTrue(req_path.is_file(), f"missing {rel}")
            lines = [ln.strip() for ln in req_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            pkg_count = 0
            in_pkg = False
            has_hash = False
            for ln in lines:
                if ln.startswith("--hash=sha256:"):
                    self.assertTrue(in_pkg, f"orphan hash line in {rel}: {ln}")
                    has_hash = True
                else:
                    if in_pkg:
                        self.assertTrue(has_hash, f"package missing sha256 hash in {rel}")
                    self.assertRegex(ln, r"^[A-Za-z0-9_.-]+==", f"unpinned package line in {rel}: {ln}")
                    pkg_count += 1
                    in_pkg = True
                    has_hash = False
            self.assertGreater(pkg_count, 0, f"no packages found in {rel}")
            self.assertTrue(has_hash, f"last package missing sha256 hash in {rel}")

        # 2. Every workflow pip install against requirements files must pass --require-hashes
        wf_dir = ROOT / ".github" / "workflows"
        for wf_path in sorted(wf_dir.glob("*.yml")):
            text = wf_path.read_text(encoding="utf-8")
            self.assertNotIn(
                "-SkipPublisherCheck",
                text,
                f"{wf_path.name} must not use -SkipPublisherCheck",
            )
            for idx, line in enumerate(text.splitlines(), 1):
                if "pip install" in line and ("scripts/kb/requirements.txt" in line or "requirements-dev.txt" in line):
                    self.assertIn(
                        "--require-hashes",
                        line,
                        f"{wf_path.name}:{idx} must pass --require-hashes: {line.strip()}",
                    )

        # 3. kb-curator.yml and kb-freshness.yml must not interpolate inputs.* in run:
        for wf_name in ("kb-curator.yml", "kb-freshness.yml"):
            text = (wf_dir / wf_name).read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), 1):
                if "run:" in line:
                    self.assertNotIn(
                        "${{ inputs.",
                        line,
                        f"{wf_name}:{idx} must bind inputs.* via env:, not run:",
                    )

        # 4. reusable-security.yml preserves literal SHA checkout and uses hashed pip-audit lock
        rs_text = (wf_dir / "reusable-security.yml").read_text(encoding="utf-8")
        self.assertIn("ref: '0d35793ce98474b78ec8d53bc75b1a4789f43865'", rs_text)
        self.assertIn("--require-hashes -r scripts/ops/requirements-dev-pip-audit.txt", rs_text)

        # 5. hygiene.yml checks Install-PinnedPsModule.ps1 help parity
        hygiene_text = (wf_dir / "hygiene.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/ops/Install-PinnedPsModule.ps1", hygiene_text)


class L0SubstantiveDiffTests(unittest.TestCase):
    def test_has_substantive_upstream_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
            (repo / "contracts").mkdir()
            (repo / "contracts" / "a.json").write_text("{}\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "base"], check=True, capture_output=True)
            sha1 = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

            (repo / ".github" / "workflows").mkdir(parents=True)
            (repo / ".github" / "workflows" / "hygiene.yml").write_text("name: h\n", encoding="utf-8")
            (repo / "sbom.spdx.json").write_text("{}\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "ci only"], check=True, capture_output=True)
            sha2 = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

            self.assertFalse(AUDIT_FAMILY_PINS.has_substantive_upstream_changes(repo, sha1, sha2))

            (repo / "contracts" / "a.json").write_text('{"v": 2}\n', encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "contract change"], check=True, capture_output=True)
            sha3 = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

            self.assertTrue(AUDIT_FAMILY_PINS.has_substantive_upstream_changes(repo, sha1, sha3))


def _parse_frontmatter_tools(md_text: str) -> list[str] | None:
    m = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n", md_text)
    if not m:
        return None
    for line in m.group(1).splitlines():
        kv = re.match(r"^tools:\s*\[(.*?)\]\s*$", line)
        if kv:
            raw = kv.group(1).strip()
            if not raw:
                return []
            return [item.strip().strip('"').strip("'") for item in raw.split(",") if item.strip()]
    return None


class CopilotIntegrationTests(unittest.TestCase):
    def test_copilot_instructions_exists_and_references_core_docs(self):
        path = ROOT / ".github" / "copilot-instructions.md"
        self.assertTrue(path.is_file(), ".github/copilot-instructions.md must exist")
        text = path.read_text(encoding="utf-8")
        self.assertIn("AGENTS.md", text)
        self.assertIn("pr_preflight.py", text)

    def test_path_specific_instructions_frontmatter(self):
        inst_dir = ROOT / ".github" / "instructions"
        files = sorted(inst_dir.glob("*.instructions.md"))
        self.assertGreaterEqual(len(files), 4)
        allowed_exclude = {"code-review", "coding-agent"}
        for path in files:
            meta = _parse_frontmatter(path.read_text(encoding="utf-8"))
            self.assertTrue(meta.get("applyTo"), f"missing applyTo in {path.name}")
            if "excludeAgent" in meta:
                self.assertIn(meta["excludeAgent"], allowed_exclude, f"invalid excludeAgent in {path.name}")
        review_meta = _parse_frontmatter((inst_dir / "code-review.instructions.md").read_text(encoding="utf-8"))
        self.assertEqual(review_meta.get("excludeAgent"), "coding-agent")

    def test_custom_agents_and_readonly_reviewer(self):
        agents_dir = ROOT / ".github" / "agents"
        files = sorted(agents_dir.glob("*.agent.md"))
        self.assertGreaterEqual(len(files), 3)
        for path in files:
            text = path.read_text(encoding="utf-8")
            meta = _parse_frontmatter(text)
            self.assertTrue(meta.get("name"), f"missing name in {path.name}")
            self.assertTrue(meta.get("description"), f"missing description in {path.name}")
        reviewer_tools = _parse_frontmatter_tools((agents_dir / "avd-ops-reviewer.agent.md").read_text(encoding="utf-8"))
        self.assertIsNotNone(reviewer_tools, "avd-ops-reviewer must restrict tools explicitly")
        assert reviewer_tools is not None
        self.assertTrue(set(reviewer_tools).issubset({"read", "search"}), f"reviewer must be read-only: {reviewer_tools}")
        for forbidden in ("edit", "write", "shell", "execute", "bash"):
            self.assertNotIn(forbidden, reviewer_tools)

    def test_prompt_files_reference_valid_agents(self):
        agent_names = {
            _parse_frontmatter(p.read_text(encoding="utf-8")).get("name", "")
            for p in (ROOT / ".github" / "agents").glob("*.agent.md")
        }
        valid_agents = {"ask", "edit", "agent"} | {n for n in agent_names if n}
        prompts = sorted((ROOT / ".github" / "prompts").glob("*.prompt.md"))
        self.assertGreaterEqual(len(prompts), 3)
        for path in prompts:
            meta = _parse_frontmatter(path.read_text(encoding="utf-8"))
            self.assertTrue(meta.get("description"), f"missing description in {path.name}")
            self.assertIn(meta.get("agent"), valid_agents, f"invalid agent in {path.name}")

    def test_copilot_hooks_schema_and_scripts(self):
        hook_path = ROOT / ".github" / "hooks" / "avd-ops.json"
        self.assertTrue(hook_path.is_file(), ".github/hooks/avd-ops.json must exist")
        cfg = json.loads(hook_path.read_text(encoding="utf-8"))
        self.assertEqual(cfg.get("version"), 1)
        hooks = cfg.get("hooks", {})
        self.assertIn("sessionStart", hooks)
        self.assertIn("sessionEnd", hooks)
        for event_name in ("sessionStart", "sessionEnd"):
            entries = hooks[event_name]
            self.assertTrue(entries, f"{event_name} must define at least one hook")
            for entry in entries:
                self.assertEqual(entry.get("type"), "command")
                self.assertTrue(entry.get("bash"), f"{event_name} missing bash command")
                self.assertTrue(entry.get("powershell"), f"{event_name} missing powershell command")
        start_blob = json.dumps(hooks["sessionStart"])
        end_blob = json.dumps(hooks["sessionEnd"])
        self.assertIn("scripts/kb/handoffs.py", start_blob)
        self.assertIn("scripts/kb/capture_check.py", end_blob)
        self.assertTrue((ROOT / "scripts" / "kb" / "handoffs.py").is_file())
        self.assertTrue((ROOT / "scripts" / "kb" / "capture_check.py").is_file())

    def test_copilot_setup_steps_workflow_hardened(self):
        wf_path = ROOT / ".github" / "workflows" / "copilot-setup-steps.yml"
        self.assertTrue(wf_path.is_file(), ".github/workflows/copilot-setup-steps.yml must exist")
        text = wf_path.read_text(encoding="utf-8")
        self.assertIn("copilot-setup-steps:", text)
        self.assertIn("contents: read", text)
        self.assertIn("persist-credentials: false", text)
        findings = GH_ORG_AUDIT.audit_repo_workflows_static(ROOT, "avd-ops", "pre-beta")
        setup_findings = [f for f in findings if "copilot-setup-steps.yml" in f.get("detail", "")]
        self.assertEqual(setup_findings, [], f"unexpected audit findings: {setup_findings}")

    def test_pr_preflight_detects_copilot_files(self):
        self.assertTrue(PR_PREFLIGHT._needs_ops_checks([".github/copilot-instructions.md"], False))
        self.assertTrue(PR_PREFLIGHT._needs_ops_checks([".github/hooks/avd-ops.json"], False))
        self.assertTrue(PR_PREFLIGHT._needs_ops_checks([".github/agents/avd-ops-reviewer.agent.md"], False))
        self.assertTrue(PR_PREFLIGHT._needs_kb_checks([".github/copilot-instructions.md"], False))
        self.assertTrue(PR_PREFLIGHT._needs_kb_checks([".github/hooks/avd-ops.json"], False))


if __name__ == "__main__":
    unittest.main()
