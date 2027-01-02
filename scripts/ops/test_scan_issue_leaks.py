"""Unit tests for scripts/ops/scan_issue_leaks.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_issue_leaks as scanner


class TestScanIssueLeaks(unittest.TestCase):
    def test_clean_public_text_produces_zero_findings(self) -> None:
        sample = (
            "Bug in Step 2 preflight with contoso.com and user@contoso.com.\n"
            "Example sub: /subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-avd\n"
            "Synthetic ID: 11111111-2222-3333-4444-555555555555\n"
            "Role Reader: acdd72a7-3385-48ef-bd42-f606fba81ae7\n"
            "Private IP: 10.1.0.4, RFC 5737: 203.0.113.10, CGNAT: 100.64.0.5\n"
            "Version: v1.2.3.4, placeholder tenant contoso.onmicrosoft.com\n"
            "Author email: 12345+dev@users.noreply.github.com\n"
            "Path: C:\\Users\\username\\work and /Users/alice/test\n"
            "Config: password=<secret> apiKey=$API_KEY\n"
        )
        res = scanner.scan_text(sample)
        self.assertFalse(res["has_leaks"], msg=f"unexpected findings: {res}")
        self.assertFalse(res["has_secrets"])
        self.assertEqual(res["categories"], [])

    def test_detects_secrets_without_echoing_values(self) -> None:
        fake_pat = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"
        fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abc123def456"
        fake_sas = "https://stfake99.blob.core.windows.net/c?sv=2024-01-01&sig=AbCdEfGhIjKlMnOpQrStUv"
        sample = (
            "-----BEGIN RSA PRIVATE KEY-----\n"
            f"token={fake_pat}\n"
            f"jwt={fake_jwt}\n"
            f"sas={fake_sas}\n"
            "AccountKey=dGhpc2lzYWZha2VhY2NvdW50a2V5MTIzNDU2Nzg5MA==\n"
            "clientSecret: \"SuperSensitiveLabValue123\"\n"
        )
        res = scanner.scan_text(sample)
        self.assertTrue(res["has_leaks"])
        self.assertTrue(res["has_secrets"])
        ids = {c["id"] for c in res["categories"]}
        self.assertIn("pem_private_key", ids)
        self.assertIn("github_token", ids)
        self.assertIn("jwt_token", ids)
        self.assertIn("azure_sas_sig", ids)
        self.assertIn("azure_storage_or_key", ids)
        self.assertIn("assigned_secret", ids)

        serialized = json.dumps(res)
        for raw in (fake_pat, fake_jwt, "AbCdEfGhIjKlMnOpQrStUv", "SuperSensitiveLabValue123", "stfake99"):
            self.assertNotIn(raw, serialized)

    def test_detects_identifiers_and_sovereign_endpoints_without_echoing_values(self) -> None:
        sub_guid = "a1b2c3d4-e5f6-4789-8012-3456789abcde"
        obj_guid = "f0e1d2c3-b4a5-4678-9012-fedcba987654"
        sample = (
            f"Failed on /subscriptions/{sub_guid}/resourceGroups/rg-prod\n"
            f"Object ID: {obj_guid}\n"
            "Tenant: sub.realcompany.onmicrosoft.us\n"
            "Vault: https://kv-realorg-01.vault.usgovcloudapi.net/\n"
            "Storage: https://stsecret01.blob.eaglex.ic.gov/profiles\n"
            "Contact: jdoe@realcompany.com\n"
            "Client IP: 198.20.45.12\n"
            "Log: C:\\Users\\jdoe\\AppData\\Local\\avd.log\n"
        )
        res = scanner.scan_text(sample)
        self.assertTrue(res["has_leaks"])
        self.assertFalse(res["has_secrets"])
        ids = {c["id"] for c in res["categories"]}
        self.assertEqual(
            ids,
            {
                "arm_subscription_id",
                "guid",
                "onmicrosoft_domain",
                "azure_endpoint",
                "email_address",
                "public_ipv4",
                "local_user_path",
            },
        )
        serialized = json.dumps(res)
        for raw in (sub_guid, obj_guid, "realcompany", "kv-realorg-01", "stsecret01", "jdoe", "198.20.45.12"):
            self.assertNotIn(raw, serialized)

    def test_warning_comment_contains_no_raw_values_and_mentions_edit_history(self) -> None:
        res = scanner.scan_text("email: person@privatecorp.org")
        body = scanner._format_warning_body(res, scrubbed=False)
        self.assertIn(scanner.COMMENT_MARKER, body)
        self.assertIn("edit history", body)
        self.assertNotIn("privatecorp", body)
        self.assertNotIn("person@", body)

    def test_detects_banned_terms_from_repos_file_without_echoing_values(self) -> None:
        synthetic_terms = ["acmewidgets", "projectzephyr"]
        sample = "Deployed via AcmeWidgets, not acmewidgets-extra, and ProjectZephyr."
        res = scanner.scan_text(sample, banned_terms=synthetic_terms)
        self.assertTrue(res["has_leaks"])
        self.assertFalse(res["has_secrets"])
        by_id = {c["id"]: c for c in res["categories"]}
        self.assertIn("banned_name", by_id)
        self.assertEqual(by_id["banned_name"]["count"], 2)

        serialized = json.dumps(res)
        warning = scanner._format_warning_body(res, scrubbed=False)
        for term in synthetic_terms:
            self.assertNotIn(term, serialized.lower())
            self.assertNotIn(term, warning.lower())

        with tempfile.TemporaryDirectory() as tmp:
            repos_path = Path(tmp) / "repos.json"
            repos_path.write_text(json.dumps({"banned": synthetic_terms}), encoding="utf-8")
            loaded = scanner.load_banned_terms(repos_path)
            self.assertEqual(loaded, tuple(synthetic_terms))
            res_clean = scanner.scan_text("acmewidgets-extra is unrelated", banned_terms=loaded)
            self.assertFalse(res_clean["has_leaks"])
            with self.assertRaises(FileNotFoundError):
                scanner.load_banned_terms(Path(tmp) / "missing.json")


if __name__ == "__main__":
    unittest.main()
