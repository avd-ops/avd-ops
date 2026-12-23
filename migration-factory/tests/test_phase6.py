# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 6 tests: PowerShell AST/dry-run validation and separation from portal/Insights collectors."""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.binder.bind import bind_target_state, generate_synthetic_vault
from avdmf.core.analyze import analyze_estate
from avdmf.core.contracts import get_repo_root
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_file
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.waves import solve_migration_waves


class Phase6PowerShellTest(unittest.TestCase):
    def test_public_portal_and_insights_collector_graduated_out(self) -> None:
        repo_root = get_repo_root()
        self.assertFalse((repo_root / "site").exists())
        self.assertFalse((repo_root / "Publish-AvdMigrationPortal.ps1").exists())
        self.assertFalse((repo_root / "scripts" / "collectors" / "Export-AvdInsightsUsage.ps1").exists())

    def test_powershell_ast_syntax_and_whatif_dry_run(self) -> None:
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if not pwsh:
            self.skipTest("Neither pwsh nor powershell found on PATH")

        repo_root = get_repo_root()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            eng_dir = root / "engagement"
            vault_dir = root / "vault"
            out_dir = root / "bound"

            generate_synthetic_estate(
                eng_dir,
                archetype="small-avd",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            run_decision_gate(eng_dir)
            analyze_estate(eng_dir)
            design_target_state(eng_dir)
            solve_migration_waves(eng_dir)
            generate_synthetic_vault(eng_dir, vault_dir, seed=42)
            bind_target_state(eng_dir, vault_dir, out_dir)

            collector_scripts = list((repo_root / "scripts" / "collectors").glob("*.ps1"))
            root_scripts = [
                repo_root / "Invoke-AvdMigrationFactory.ps1",
            ]
            for r_script in root_scripts:
                self.assertTrue(r_script.is_file(), f"Missing root script {r_script}")
                assert_clean_file(r_script, allow_doc_placeholders=True)

            wave_scripts = list((out_dir / "waves").glob("*.ps1"))
            all_scripts = root_scripts + collector_scripts + wave_scripts
            self.assertGreaterEqual(len(all_scripts), 8)

            for script_path in all_scripts:
                escaped = str(script_path).replace("'", "''")
                cmd = (
                    "$errors = $null; $tokens = $null; "
                    f"[void][System.Management.Automation.Language.Parser]::ParseFile('{escaped}', [ref]$tokens, [ref]$errors); "
                    "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_.ToString() }; exit 1 }"
                )
                proc = subprocess.run(
                    [pwsh, "-NoProfile", "-NonInteractive", "-Command", cmd],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"PowerShell AST syntax error in {script_path.name}: {proc.stderr or proc.stdout}",
                )

            ver_proc = subprocess.run(
                [pwsh, "-NoProfile", "-NonInteractive", "-Command", "$PSVersionTable.PSVersion.Major"],
                capture_output=True,
                text=True,
                check=False,
            )
            if ver_proc.returncode == 0 and ver_proc.stdout.strip().isdigit() and int(ver_proc.stdout.strip()) >= 7:
                prestage = out_dir / "waves" / "wave-00-prestage.ps1"
                pre_proc = subprocess.run(
                    [pwsh, "-NoProfile", "-NonInteractive", "-File", str(prestage), "-WhatIf"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(pre_proc.returncode, 0, pre_proc.stderr or pre_proc.stdout)
                self.assertIn("AVDMF-STATE", pre_proc.stdout)

                invoke_script = repo_root / "Invoke-AvdMigrationFactory.ps1"
                inv_proc = subprocess.run(
                    [pwsh, "-NoProfile", "-NonInteractive", "-File", str(invoke_script), "-Stage", "CheckPins"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(inv_proc.returncode, 0, inv_proc.stderr or inv_proc.stdout)
                self.assertIn("RESULT PASS all pinned dependencies match SHA-256 hashes", inv_proc.stdout)


if __name__ == "__main__":
    unittest.main()
