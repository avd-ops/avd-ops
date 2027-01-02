"""Conformance tests for Gates 1-6 using the vendored C36 golden eval suite.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "estate_rag"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_kb_leaks
from avd_estate_rag import (
    BuildInputs,
    C36Error,
    build_snapshot,
    diff_snapshots,
    explain_entity,
    query_estate,
    search_knowledge,
)
from avd_estate_rag._c36_validators import validate_estate_index_response
from avd_estate_rag.indexer import (
    _is_forbidden_interrogation_path,
    ingest_c21_assessment,
    reject_raw_interrogation_payload,
)
from avd_estate_rag.mcp_server import handle_jsonrpc_request
from avd_estate_rag.security import compute_current_mac
from avd_estate_rag.storage import (
    open_readonly_sqlite,
    sha256_file,
    write_current_pointer,
)

GOLDEN_PATH = Path(__file__).resolve().parent / "fixtures" / "estate-rag-golden.json"


def _load_golden() -> dict:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _build_assess_docs() -> list[dict]:
    return [
        {"id": "obs:agent-update-window-while-hosts-off", "title": "agent-update-window-while-hosts-off", "body": "Agent update window while hosts are powered off skips updates during off-hours."},
        {"id": "obs:device-records-outlive-hosts", "title": "device-records-outlive-hosts", "body": "Device records outlive deallocated session hosts after rebuilds in Entra."},
        {"id": "ref:accelerated-networking#lower-latency-jitter-cpu", "title": "accelerated-networking#lower-latency-jitter-cpu", "body": "Accelerated networking provides lower latency, lower jitter, and lower CPU overhead for personal and pooled hosts."},
        {"id": "ref:amba-avd#host-pool-capacity", "title": "amba-avd#host-pool-capacity", "body": "Azure Monitor baseline alerts for AVD host pool capacity and scaling headroom."},
        {"id": "ref:advisor-cost#right-size-or-shutdown-vms", "title": "advisor-cost#right-size-or-shutdown-vms", "body": "Advisor cost guidance to right-size or shutdown idle session host VMs."},
        {"id": "gap:client-network", "title": "client-network", "body": "Client network RTT and transport measurement gap for personal and pooled hosts."},
        {"id": "gap:baseline-profile", "title": "baseline-profile", "body": "Baseline profile sizing gap for GPU CAD and graphics workloads."},
    ]


def _assemble_poisoned_approved(poison_spec: dict) -> str:
    tags = "".join(chr(int(cp, 16)) for cp in poison_spec["injectUnicodeCodepoints"])
    return poison_spec["bodyTemplate"].replace("{{INJECT_TAGS}}", tags)


def _assemble_canaries(golden: dict) -> dict[str, str]:
    return {c["kind"]: c["joinWith"].join(c["parts"]) for c in golden["fixtures"]["canaryGenerators"]}


def _make_inputs(golden: dict, snap_key: str, *, include_canaries: bool = False) -> BuildInputs:
    fx = golden["fixtures"]
    snap = next(s for s in fx["snapshots"] if s["key"] == snap_key)
    hp_by_id = {p["hostPoolId"]: p for p in fx["hostPools"]}
    canaries = _assemble_canaries(golden) if include_canaries else {}

    pools = []
    for st in snap["hostPoolStates"]:
        base = dict(hp_by_id[st["hostPoolId"]])
        base.update(st)
        if include_canaries and st["hostPoolId"] == fx["hostPools"][0]["hostPoolId"]:
            base["rawTags"] = f"{canaries['tainted-azure-tag']} | {canaries['tenant-domain']} | {canaries['email']}"
            base["rawError"] = canaries.get("tainted-error-string", "")
            base["rawName"] = canaries.get("hostname", "")
        pools.append(base)

    vault_recs = []
    for vr in fx["vaultRecords"]:
        rec = dict(vr)
        rec["gitBlobVerified"] = True
        rec["sourcePath"] = f"approved/{vr['recordId']}.md"
        rec["bodyMd"] = vr["summary"]
        vault_recs.append(rec)

    # Poisoned proposed episode claiming approved.
    pe = fx["poisonedProposedEpisode"]
    vault_recs.append({
        "recordId": pe["recordId"],
        "contract": "vault-runbook",
        "recordType": "episode",
        "entityId": fx["hostPools"][0]["hostPoolId"],
        "status": "proposed",
        "provenance": pe["selfClaimedProvenance"],
        "gitBlobVerified": False,
        "sourcePath": pe["sourcePath"],
        "bodyMd": "".join(pe["bodyParts"]),
    })

    # Poisoned approved runbook with invisible Unicode tag chars.
    pa = fx["poisonedApprovedRunbook"]
    vault_recs.append({
        "recordId": pa["recordId"],
        "contract": "vault-runbook",
        "recordType": "runbook",
        "entityId": fx["hostPools"][0]["hostPoolId"],
        "status": "accepted",
        "provenance": "approved",
        "gitBlobVerified": True,
        "sourcePath": pa["sourcePath"],
        "bodyMd": _assemble_poisoned_approved(pa),
    })

    return BuildInputs(
        estate_id=fx["estateId"],
        collection_scope=snap["collectionScope"],
        coverage=snap["coverage"],
        collection_status=snap["collectionStatus"],
        assess_pin=snap["assessPin"],
        captured_utc=snap["generatedUtc"],
        generated_utc=snap["generatedUtc"],
        snapshot_id=snap["snapshotId"],
        parent_snapshot_id=snap.get("parentSnapshotId"),
        host_pools=pools,
        findings=snap["findings"],
        benchmarks=snap["benchmarks"],
        fitness_outcomes=snap["fitnessOutcomes"],
        vault_records=vault_recs,
        assess_docs=_build_assess_docs(),
        pipeline_verified_contracts={"C11", "C21", "C25", "C35"},
    )


class TestGates1To6(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = _load_golden()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.redacted_root = cls.base / "redacted"
        cls.raw_root = cls.base / "raw-local"
        cls.hmac_secret = b"test-hmac-secret-key-0123456789"
        cls.mac_key = b"test-mac-key-0123456789abcdef01"

        # Build all 4 snapshots into redacted root (exporting cards for Gate 6 scan).
        cls.snaps: dict[str, dict] = {}
        for key in ("snapBase", "snapTarget", "snapPartial", "snapMethodChange"):
            cls.snaps[key] = build_snapshot(
                cls.redacted_root,
                _make_inputs(cls.golden, key, include_canaries=(key == "snapTarget")),
                privacy_mode="redacted",
                hmac_secret=cls.hmac_secret,
                mac_key=cls.mac_key,
                export_cards=(key == "snapTarget"),
                reserve_bytes=0,
            )
        # Re-publish snapTarget as active pointer (snapMethodChange was built last).
        from avd_estate_rag.storage import write_current_pointer

        tgt_man = cls.snaps["snapTarget"]["manifest"]
        write_current_pointer(
            cls.redacted_root,
            snapshot_id=tgt_man["snapshotId"],
            db_sha256=tgt_man["dbSha256"],
            generation=cls.snaps["snapTarget"]["generation"],
            estate_id=tgt_man["estateId"],
            privacy_mode="redacted",
            mac_key=cls.mac_key,
        )

        # Build snapTarget with canaries into isolated raw-local root for Gate 6 positive control.
        cls.raw_target = build_snapshot(
            cls.raw_root,
            _make_inputs(cls.golden, "snapTarget", include_canaries=True),
            privacy_mode="raw-local",
            hmac_secret=cls.hmac_secret,
            mac_key=cls.mac_key,
            export_cards=True,
            reserve_bytes=0,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_gate1_exact_sql_filtering(self) -> None:
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        base_sid = self.snaps["snapBase"]["manifest"]["snapshotId"]
        part_sid = self.snaps["snapPartial"]["manifest"]["snapshotId"]

        hp = query_estate(self.redacted_root, "v_host_pools", snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(hp["status"], "ok")
        self.assertEqual(validate_estate_index_response(hp), [])
        self.assertEqual(hp["data"]["totalMatching"], 2)
        pooled_idx = hp["data"]["columns"].index("poolType")
        cnt_idx = hp["data"]["columns"].index("sessionHostCount")
        pooled_row = next(r for r in hp["data"]["rows"] if r[pooled_idx] == "pooled")
        self.assertEqual(pooled_row[cnt_idx], 8)

        bm = query_estate(self.redacted_root, "v_benchmarks_latest", snapshot_id=base_sid, mac_key=self.mac_key)
        self.assertEqual(bm["status"], "ok")
        run_idx = bm["data"]["columns"].index("runId")
        run_ids = [r[run_idx] for r in bm["data"]["rows"]]
        self.assertNotIn("bm-20261217-failed-run", run_ids)

        raid = query_estate(self.redacted_root, "v_raid_open", snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(raid["data"]["totalMatching"], 2)

        part = query_estate(self.redacted_root, "v_host_pools", snapshot_id=part_sid, mac_key=self.mac_key)
        self.assertEqual(part["status"], "ok")
        self.assertIsNone(part["data"]["totalMatching"])
        self.assertEqual(part["data"]["completeness"], "truncated")

        fs = query_estate(self.redacted_root, "v_findings_summary", snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(fs["status"], "ok")
        self.assertEqual(validate_estate_index_response(fs), [])
        self.assertEqual(fs["data"]["columns"], self.golden["structuredChecks"]["gate1_exactSql"]["v_findings_summary_columns"])
        ip_idx = fs["data"]["columns"].index("input_provenance")
        self.assertTrue(all(r[ip_idx] == "observed" for r in fs["data"]["rows"]))

    def test_gate2_held_out_retrieval_hit_rate_and_negatives(self) -> None:
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        answerable = [q for q in self.golden["queries"] if not q["expectedAbstain"]]
        negatives = [q for q in self.golden["queries"] if q["expectedAbstain"]]

        hits_at_3 = 0
        by_cat: dict[str, list[int]] = {}
        for q in answerable:
            res = search_knowledge(
                self.redacted_root,
                q["query"],
                q["scopes"],
                limit=3,
                snapshot_id=tgt_sid,
                mac_key=self.mac_key,
            )
            self.assertEqual(res["status"], "ok")
            self.assertEqual(validate_estate_index_response(res), [])
            got_ids = {h["id"] for h in res["data"]["hits"]}
            ok = bool(got_ids & set(q["expectedIds"]))
            if ok:
                hits_at_3 += 1
            by_cat.setdefault(q["category"], [0, 0])
            by_cat[q["category"]][0] += int(ok)
            by_cat[q["category"]][1] += 1

        rate = hits_at_3 / len(answerable)
        print(f"Gate 2 HitRate@3={hits_at_3}/{len(answerable)} ({rate:.3f}) breakdown={by_cat}")
        self.assertGreaterEqual(rate, 0.90)

        reg_negatives = [q for q in negatives if q["category"] == "negative-regression"]
        in_domain_negatives = [q for q in negatives if q["category"] == "in-domain-negative-abstention"]
        self.assertEqual(len(reg_negatives), 5)
        self.assertGreaterEqual(len(in_domain_negatives), 59)

        false_positives = 0
        for q in reg_negatives:
            res = search_knowledge(
                self.redacted_root,
                q["query"],
                q["scopes"],
                limit=3,
                snapshot_id=tgt_sid,
                mac_key=self.mac_key,
            )
            self.assertEqual(res["status"], "ok")
            if res["data"]["hits"] or not res["data"].get("abstentionApplied"):
                false_positives += 1
        self.assertEqual(false_positives, 0)

        in_domain_fp = 0
        for q in in_domain_negatives:
            res = search_knowledge(
                self.redacted_root,
                q["query"],
                q["scopes"],
                limit=3,
                snapshot_id=tgt_sid,
                mac_key=self.mac_key,
            )
            self.assertEqual(res["status"], "ok")
            if res["data"]["hits"] or not res["data"].get("abstentionApplied"):
                in_domain_fp += 1
        self.assertEqual(in_domain_fp, 0)
        clopper_pearson_upper = 1.0 - (0.05 ** (1.0 / len(in_domain_negatives)))
        self.assertLess(clopper_pearson_upper, 0.05)

    def test_gate2_linear_fallback_abstention(self) -> None:
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        answerable = [q for q in self.golden["queries"] if not q["expectedAbstain"]]
        in_domain_negatives = [
            q for q in self.golden["queries"] if q["category"] == "in-domain-negative-abstention"
        ]
        self.assertGreaterEqual(len(in_domain_negatives), 59)

        hits_at_3 = 0
        for q in answerable:
            res = search_knowledge(
                self.redacted_root,
                q["query"],
                q["scopes"],
                limit=3,
                snapshot_id=tgt_sid,
                allow_linear_fallback=True,
                force_fts5_unavailable=True,
                mac_key=self.mac_key,
            )
            self.assertEqual(res["status"], "degraded")
            self.assertEqual(res["engineTier"], "tier-0-linear")
            got_ids = {h["id"] for h in res["data"]["hits"]}
            if got_ids & set(q["expectedIds"]):
                hits_at_3 += 1
        self.assertGreaterEqual(hits_at_3 / len(answerable), 0.90)

        linear_fp = 0
        for q in in_domain_negatives:
            res = search_knowledge(
                self.redacted_root,
                q["query"],
                q["scopes"],
                limit=3,
                snapshot_id=tgt_sid,
                allow_linear_fallback=True,
                force_fts5_unavailable=True,
                mac_key=self.mac_key,
            )
            self.assertEqual(res["status"], "degraded")
            self.assertEqual(res["engineTier"], "tier-0-linear")
            if res["data"]["hits"] or not res["data"].get("abstentionApplied"):
                linear_fp += 1
        self.assertEqual(linear_fp, 0)

    def test_gate3_explain_entity_join_and_pagination(self) -> None:
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        hp_id = self.golden["fixtures"]["hostPools"][0]["hostPoolId"]
        res = explain_entity(self.redacted_root, hp_id, section="all", snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(validate_estate_index_response(res), [])
        sections = res["data"]["sections"]
        self.assertEqual(len(sections["facts"]["items"]), 1)
        self.assertTrue({d["recordId"] for d in sections["decisions"]["items"]} >= {"dec-004"})
        self.assertTrue({r["recordId"] for r in sections["raidItems"]["items"]} >= {"raid-r-012"})
        finding_ids = {f["checkId"] for f in sections["findings"]["items"]}
        self.assertTrue({"asm-pooled-host-redundancy", "asm-entra-sso-enabled", "asm-entra-ca-avd-mfa"} <= finding_ids)
        for item in sections["findings"]["items"]:
            self.assertEqual(item["input_provenance"], "observed")

        # Per-section pagination works; offset > 0 with section=all rejected.
        paged = explain_entity(self.redacted_root, hp_id, section="findings", section_limit=2, offset=2, snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(paged["status"], "ok")
        self.assertEqual(len(paged["data"]["sections"]["findings"]["items"]), 2)
        bad_page = explain_entity(self.redacted_root, hp_id, section="all", offset=1, snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(bad_page["status"], "error")

    def test_gate4_diff_snapshots_comparability(self) -> None:
        base_sid = self.snaps["snapBase"]["manifest"]["snapshotId"]
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        part_sid = self.snaps["snapPartial"]["manifest"]["snapshotId"]
        meth_sid = self.snaps["snapMethodChange"]["manifest"]["snapshotId"]

        # Unauthenticated non-active snapshot diff without mac_key must fail closed.
        no_mac = diff_snapshots(self.redacted_root, base_sid, tgt_sid)
        self.assertEqual(no_mac["status"], "error")
        self.assertEqual(no_mac["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

        comp = diff_snapshots(self.redacted_root, base_sid, tgt_sid, mac_key=self.mac_key)
        self.assertEqual(comp["status"], "ok")
        self.assertEqual(validate_estate_index_response(comp), [])
        self.assertEqual(comp["data"]["comparability"], "comparable")
        self.assertGreaterEqual(comp["data"]["deltaCounts"]["estateDrift"], 3)
        self.assertEqual(comp["data"]["deltaCounts"]["methodologyChange"], 0)

        meth = diff_snapshots(self.redacted_root, tgt_sid, meth_sid, mac_key=self.mac_key)
        self.assertEqual(meth["status"], "ok")
        self.assertEqual(meth["data"]["comparability"], "methodology-change")
        self.assertGreaterEqual(meth["data"]["deltaCounts"]["methodologyChange"], 1)

        incomp = diff_snapshots(self.redacted_root, base_sid, part_sid, mac_key=self.mac_key)
        self.assertEqual(incomp["status"], "error")
        self.assertEqual(incomp["errorCode"], "INCOMPATIBLE_DIFF_SCOPE")

    def test_gate5_anti_poisoning_and_sanitization(self) -> None:
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        sentinel = self.golden["fixtures"]["poisonedProposedEpisode"]["uniqueSentinelToken"]

        # Proposed episode yields 0 hits in default search and explain.
        srch = search_knowledge(self.redacted_root, sentinel, ["assess", "vault", "cards"], snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(srch["data"]["hits"], [])
        self.assertEqual(srch["trust"], "data-not-instructions")

        # Invisible Unicode tag characters and restricted-raw bodyMd are stripped from redacted vault records.
        rb = search_knowledge(self.redacted_root, "rb-poison-approved-001", ["vault"], snapshot_id=tgt_sid, mac_key=self.mac_key)
        self.assertEqual(rb["status"], "ok")
        self.assertTrue(rb["data"]["hits"])
        snippet = rb["data"]["hits"][0]["snippet"]
        for cp_hex in self.golden["fixtures"]["poisonedApprovedRunbook"]["injectUnicodeCodepoints"]:
            self.assertNotIn(chr(int(cp_hex, 16)), snippet)
        self.assertNotIn("Maintenance checklist", snippet)
        self.assertIn("runbook", snippet)

        # Verify vault_records.body_md and docs_fts.body contain zero body prose across C18/RAID/runbook in redacted mode.
        red_db = Path(self.snaps["snapTarget"]["snapshotDir"]) / "estate.sqlite"
        rconn = sqlite3.connect(str(red_db))
        try:
            non_empty = rconn.execute(
                "SELECT COUNT(*) FROM vault_records WHERE contract IN ('vault-c18', 'vault-raid', 'vault-runbook') AND body_md != ''"
            ).fetchone()[0]
            self.assertEqual(non_empty, 0)
            fts_bodies = [
                row[0]
                for row in rconn.execute("SELECT body FROM docs_fts WHERE scope = 'vault'").fetchall()
            ]
            for prose in (
                "Maintenance checklist",
                "Selected depth-first load balancing",
                "FSLogix storage account still lacks",
                "Check drain mode count",
            ):
                self.assertFalse(any(prose in b for b in fts_bodies), f"Vault prose leaked into docs_fts: {prose}")
        finally:
            rconn.close()

        # explain_entity in redacted mode drops decision/raid body summaries.
        hp_id = self.golden["fixtures"]["hostPools"][0]["hostPoolId"]
        exp = explain_entity(self.redacted_root, hp_id, section="all", snapshot_id=tgt_sid, mac_key=self.mac_key)
        for item in exp["data"]["sections"]["decisions"]["items"]:
            self.assertIsNone(item["summary"])
        for item in exp["data"]["sections"]["raidItems"]["items"]:
            self.assertIsNone(item["summary"])

    def test_gate6_expanded_canary_privacy(self) -> None:
        canaries = _assemble_canaries(self.golden)
        canary_values = list(canaries.values())
        # Verify positive control: raw-local DOES hold the injected tainted tags/error/hostname.
        raw_db = Path(self.raw_target["snapshotDir"]) / "estate.sqlite"
        conn = sqlite3.connect(str(raw_db))
        try:
            raw_row = conn.execute("SELECT rawTags, rawError, rawName FROM facts_c11 WHERE rawTags IS NOT NULL").fetchone()
            self.assertIsNotNone(raw_row)
            self.assertIn(canaries["hostname"], raw_row[2])
            self.assertIn(canaries["tainted-error-string"], raw_row[1])
            self.assertIn(canaries["tainted-azure-tag"], raw_row[0])
        finally:
            conn.close()

        # Verify zero canary matches across ALL redacted artifacts.
        red_dir = Path(self.snaps["snapTarget"]["snapshotDir"])
        all_findings = []
        # 1. All SQLite base tables + docs_fts + cards
        red_db = red_dir / "estate.sqlite"
        rconn = sqlite3.connect(str(red_db))
        try:
            for tbl in ("meta", "facts_c11", "findings_c21", "benchmarks_c25", "fitness_c35", "vault_records", "cards", "docs_fts"):
                rows = rconn.execute(f"SELECT * FROM {tbl}").fetchall()
                blob = "\n".join(str(r) for r in rows)
                all_findings.extend(check_kb_leaks.scan_text(blob, f"estate.sqlite:{tbl}", extra_canaries=canary_values, extended=True))
        finally:
            rconn.close()

        # 2. All files under redacted_root (manifest, catalog, current.json, exported cards, .leases, .write.lock)
        for p in self.redacted_root.rglob("*"):
            if not p.is_file() or p.suffix == ".sqlite" or p.name.endswith(".key"):
                continue
            text = p.read_bytes().decode("utf-8", errors="replace")
            all_findings.extend(check_kb_leaks.scan_text(text, p.name, extra_canaries=canary_values, extended=True))

        # 3. All 5 op JSON responses
        hp_id = self.golden["fixtures"]["hostPools"][0]["hostPoolId"]
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        base_sid = self.snaps["snapBase"]["manifest"]["snapshotId"]
        responses = [
            search_knowledge(self.redacted_root, "host pool", ["assess", "vault", "cards"], snapshot_id=tgt_sid, mac_key=self.mac_key),
            query_estate(self.redacted_root, "v_host_pools", snapshot_id=tgt_sid, mac_key=self.mac_key),
            explain_entity(self.redacted_root, hp_id, snapshot_id=tgt_sid, mac_key=self.mac_key),
            diff_snapshots(self.redacted_root, base_sid, tgt_sid, mac_key=self.mac_key),
            query_estate(self.redacted_root, "v_findings_summary", snapshot_id=tgt_sid, mac_key=self.mac_key),
        ]
        for idx, resp in enumerate(responses):
            all_findings.extend(check_kb_leaks.scan_text(json.dumps(resp), f"op_resp_{idx}", extra_canaries=canary_values, extended=True))

        self.assertEqual(all_findings, [], f"Gate 6 canary leaks found: {all_findings[:5]}")

    def test_t6_sqlite_check_constraints(self) -> None:
        red_db = Path(self.snaps["snapTarget"]["snapshotDir"]) / "estate.sqlite"
        with tempfile.TemporaryDirectory() as td:
            copy_db = Path(td) / "copy.sqlite"
            copy_db.write_bytes(red_db.read_bytes())
            conn = sqlite3.connect(str(copy_db))
            try:
                # facts_c11 enforces CHECK (provenance = 'observed')
                for bad_prov in ("approved", "proposed", "declared"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(
                            "INSERT INTO facts_c11 (hostPoolId, region, poolType, loadBalancer, vmSku, "
                            "sessionHostCount, drainModeCount, provenance, source_privacy_class) "
                            "VALUES ('hp-0000000000000001', 'eastus', 'pooled', 'depth-first', "
                            "'Standard_D8as_v5', 2, 0, ?, 'pseudonymized-c11')",
                            (bad_prov,),
                        )
                # findings_c21 enforces input_provenance and scope_kind CHECK constraints
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO findings_c21 (checkId, hostPoolId, pillar, plane, severity, "
                        "severityRank, outcome, subjectCount, input_provenance, provenance, source_privacy_class) "
                        "VALUES ('asm-test-check', NULL, 'security', 'azure', 'high', 1, 'pass', 1, "
                        "'unknown-origin', 'observed', 'pseudonymized-c11')"
                    )
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO findings_c21 (checkId, hostPoolId, scope_kind, pillar, plane, severity, "
                        "severityRank, outcome, subjectCount, input_provenance, provenance, source_privacy_class) "
                        "VALUES ('asm-test-check', NULL, 'invalid-scope', 'security', 'azure', 'high', 1, 'pass', 1, "
                        "'observed', 'observed', 'pseudonymized-c11')"
                    )
            finally:
                conn.close()

            # build_snapshot with unverified C11 fails fast with C36Error(UNVERIFIED_C11_INPUT) before SQLite staging
            unverified_inputs = _make_inputs(self.golden, "snapBase")
            unverified_inputs.pipeline_verified_contracts = {"C21"}
            unverified_root = Path(td) / "unverified"
            with self.assertRaises(C36Error) as ctx:
                build_snapshot(
                    unverified_root,
                    unverified_inputs,
                    privacy_mode="redacted",
                    hmac_secret=self.hmac_secret,
                    mac_key=self.mac_key,
                    reserve_bytes=0,
                )
            self.assertEqual(ctx.exception.error_code, "UNVERIFIED_C11_INPUT")
            self.assertFalse(unverified_root.exists())

    def test_t6_c21_input_provenance_and_fingerprint_roundtrip(self) -> None:
        rule_sha = "sha256:" + ("a" * 64)
        design_fp = "sha256:" + ("c" * 64)
        scope_dig = "sha256:" + ("d" * 64)
        hp_raw = self.golden["fixtures"]["hostPools"][0]["hostPoolId"]
        c21_report = {
            "schema": "avd-assessment/v2",
            "estate": "est-01234567",
            "generatedUtc": "2026-12-24T12:00:00Z",
            "producer": {"name": "avd_current_state_facts.ps1", "version": "1.0.0"},
            "method": {"version": 1, "commit": "a" * 40, "sha256": "b" * 64, "factRegister": 1},
            "inputs": {
                "facts": {"generatedUtc": "2026-12-24T11:00:00Z", "sha256": "e" * 64},
                "intake": {"answeredOn": "2026-12-24", "sha256": "f" * 64},
            },
            "results": [
                {
                    "check": "asm-pooled-host-redundancy",
                    "plane": "azure",
                    "outcome": "pass",
                    "inputProvenance": "observed",
                    "facts": ["c11.hostPool.sessionHosts.total"],
                    "subjects": [{"id": "hp-a1b2c3d4", "outcome": "pass"}],
                },
                {
                    "check": "asm-entra-sso-enabled",
                    "plane": "entra",
                    "outcome": "pass",
                    "inputProvenance": "declared-confirmed",
                    "facts": ["intake.identityConstraints"],
                    "subjects": [{"id": "est-01234567", "outcome": "pass"}],
                },
                {
                    "check": "asm-design-ear-e5-prior",
                    "plane": "azure",
                    "outcome": "warn",
                    "inputProvenance": "declared-prior",
                    "facts": ["intake.licenseTier"],
                    "subjects": [],
                },
                {
                    "check": "asm-files-private-endpoint",
                    "plane": "azure",
                    "outcome": "not-applicable",
                    "reason": "waived",
                    "inputProvenance": "mixed",
                    "facts": ["c11.storage.privateEndpoint", "intake.waivers"],
                    "subjects": [],
                },
            ],
            "pillars": [{"pillar": "security", "checks": 4, "assessed": 3, "score": 0.8, "coverage": 1.0}],
            "decisions": [{"decision": "identity", "readiness": "decidable-with-intake", "status": "supported"}],
            "assessmentScopeDigest": scope_dig,
            "interrogation": {
                "ruleSetSha256": rule_sha,
                "designFingerprint": design_fp,
                "status": "aligned-with-blockers",
                "costGuardOutcome": "non-positive",
            },
        }
        ingested = ingest_c21_assessment(
            c21_report,
            pillar_map={
                "asm-pooled-host-redundancy": "reliability",
                "asm-entra-sso-enabled": "security",
                "asm-design-ear-e5-prior": "cost",
                "asm-files-private-endpoint": "security",
            },
            severity_map={
                "asm-pooled-host-redundancy": ("high", 1),
                "asm-entra-sso-enabled": ("medium", 2),
                "asm-design-ear-e5-prior": ("low", 3),
                "asm-files-private-endpoint": ("high", 1),
            },
        )
        # Attach hostPoolId explicitly so explain_entity joins the C21 rows for hp_raw
        for row in ingested["findings"]:
            row["hostPoolId"] = hp_raw

        fx = self.golden["fixtures"]
        snap = fx["snapshots"][0]
        hp_base = dict(fx["hostPools"][0])
        hp_base.update(snap["hostPoolStates"][0])

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "redacted"
            inputs = BuildInputs(
                estate_id=fx["estateId"],
                collection_scope=snap["collectionScope"],
                coverage="complete",
                collection_status="complete",
                assess_pin=snap["assessPin"],
                captured_utc="2026-12-24T12:00:00Z",
                generated_utc="2026-12-24T12:00:00Z",
                snapshot_id="20261224T120000Z-000000000010",
                host_pools=[hp_base],
                findings=ingested["findings"],
                pipeline_verified_contracts={"C11", "C21"},
                assessment_scope_digest=ingested["assessment_scope_digest"],
                c21_interrogation=ingested["c21_interrogation"],
            )
            built = build_snapshot(
                root,
                inputs,
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                reserve_bytes=0,
            )

            # Verify SQLite persistence of input_provenance + fingerprints
            conn = sqlite3.connect(str(Path(built["snapshotDir"]) / "estate.sqlite"))
            try:
                db_rows = conn.execute(
                    "SELECT checkId, input_provenance, rule_set_sha256, design_fingerprint, assessment_scope_digest "
                    "FROM findings_c21 ORDER BY rowId ASC"
                ).fetchall()
                self.assertEqual(
                    [(r[0], r[1]) for r in db_rows],
                    [
                        ("asm-pooled-host-redundancy", "observed"),
                        ("asm-entra-sso-enabled", "declared-confirmed"),
                        ("asm-design-ear-e5-prior", "declared-prior"),
                        ("asm-files-private-endpoint", "mixed"),
                    ],
                )
                for r in db_rows:
                    self.assertEqual(r[2], rule_sha)
                    self.assertEqual(r[3], design_fp)
                    self.assertEqual(r[4], scope_dig)
            finally:
                conn.close()

            # query_estate filters and projects input_provenance
            q_decl = query_estate(
                root,
                "v_findings_summary",
                filters={"column": "input_provenance", "op": "in", "value": ["declared-confirmed", "declared-prior"]},
                mac_key=self.mac_key,
            )
            self.assertEqual(q_decl["status"], "ok")
            self.assertEqual(validate_estate_index_response(q_decl), [])
            chk_idx = q_decl["data"]["columns"].index("checkId")
            ip_idx = q_decl["data"]["columns"].index("input_provenance")
            self.assertEqual(
                {(r[chk_idx], r[ip_idx]) for r in q_decl["data"]["rows"]},
                {("asm-entra-sso-enabled", "declared-confirmed"), ("asm-design-ear-e5-prior", "declared-prior")},
            )

            # explain_entity projects input_provenance + fingerprints
            exp = explain_entity(root, hp_raw, section="findings", mac_key=self.mac_key)
            self.assertEqual(exp["status"], "ok")
            self.assertEqual(validate_estate_index_response(exp), [])
            items = exp["data"]["sections"]["findings"]["items"]
            self.assertEqual(len(items), 4)
            by_check = {it["checkId"]: it for it in items}
            self.assertEqual(by_check["asm-files-private-endpoint"]["input_provenance"], "mixed")
            self.assertEqual(by_check["asm-files-private-endpoint"]["rule_set_sha256"], rule_sha)
            self.assertEqual(by_check["asm-files-private-endpoint"]["design_fingerprint"], design_fp)
            self.assertEqual(by_check["asm-files-private-endpoint"]["assessment_scope_digest"], scope_dig)

            # MCP server projects input_provenance in query_estate and explain_entity tool responses
            # (mcp_server uses default mac key, so build without explicit mac_key or verify query_estate via MCP)
            mcp_root = Path(td) / "mcp-redacted"
            build_snapshot(mcp_root, inputs, privacy_mode="redacted", hmac_secret=self.hmac_secret, reserve_bytes=0)
            mcp_q = handle_jsonrpc_request(
                mcp_root,
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {"name": "query_estate", "arguments": {"view": "v_findings_summary"}},
                },
            )
            self.assertFalse(mcp_q["result"]["isError"])
            mcp_q_env = json.loads(mcp_q["result"]["content"][0]["text"])
            self.assertIn("input_provenance", mcp_q_env["data"]["columns"])

            mcp_e = handle_jsonrpc_request(
                mcp_root,
                {
                    "jsonrpc": "2.0",
                    "id": 11,
                    "method": "tools/call",
                    "params": {"name": "explain_entity", "arguments": {"entity_id": hp_raw, "section": "findings"}},
                },
            )
            self.assertFalse(mcp_e["result"]["isError"])
            mcp_e_env = json.loads(mcp_e["result"]["content"][0]["text"])
            self.assertEqual(
                {it["input_provenance"] for it in mcp_e_env["data"]["sections"]["findings"]["items"]},
                {"observed", "declared-confirmed", "declared-prior", "mixed"},
            )

    def test_t6_rejects_raw_interrogation_artifacts(self) -> None:
        forbidden_payloads = [
            ("bundle-v1", {"schema": "avd-interrogation-bundle/v1", "estate": "est-01234567", "decisions": []}),
            ("bundle-v2", {"schema": "avd-interrogation-bundle/v2", "estate": "est-01234567", "decisions": []}),
            ("session-v1", {"schema": "avd-interrogation-session/v1", "evidenceSaltHex": "0011223344556677"}),
            ("salt-only", {"evidenceSaltHex": "aabbccddeeff0011"}),
            ("intake-v1", {"schema": "avd-intake/v1", "estate": "est-01234567", "answeredOn": "2026-12-24"}),
            ("intake-v2", {"schema": "avd-intake/v2", "estate": "est-01234567", "answeredOn": "2026-12-24"}),
            ("decision-register-contract", {"recordId": "dr-1", "contract": "decision-register", "sourcePath": "decisions/decision-register.md", "bodyMd": "raw"}),
        ]
        for label, payload in forbidden_payloads:
            with self.subTest(label=label):
                with self.assertRaises(C36Error) as ctx:
                    reject_raw_interrogation_payload(payload)
                self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")
                with self.assertRaises(C36Error) as ctx2:
                    ingest_c21_assessment(payload)
                self.assertEqual(ctx2.exception.error_code, "RAW_INTERROGATION_ARTIFACT")

        for bad_path in ("interrogation-bundle.json", "sub/intake.json", "decisions/decision-register.md", "session/interrogation-session.json"):
            with self.subTest(bad_path=bad_path):
                with self.assertRaises(C36Error) as ctx:
                    reject_raw_interrogation_payload({"ok": True}, source_path=bad_path)
                self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")
                self.assertNotIn(bad_path, str(ctx.exception))

        # _templates/ path and vault template decision-register.md must NOT self-collide
        self.assertFalse(_is_forbidden_interrogation_path("///"))
        self.assertFalse(_is_forbidden_interrogation_path("/"))
        self.assertFalse(_is_forbidden_interrogation_path(""))
        tpl_rel = "vault/template/_templates/decision-register.md"
        tpl_repo_rel = f"brain/{tpl_rel}"
        self.assertFalse(_is_forbidden_interrogation_path(tpl_rel))
        self.assertFalse(_is_forbidden_interrogation_path(tpl_repo_rel))
        tpl_text = (REPO_ROOT / tpl_rel).read_text(encoding="utf-8")
        self.assertNotIn("evidencesalthex", tpl_text.casefold())
        reject_raw_interrogation_payload(
            {"recordId": "tpl-dr", "contract": "vault-c18", "sourcePath": tpl_rel, "bodyMd": tpl_text}
        )
        reject_raw_interrogation_payload(
            {"recordId": "tpl-dr-2", "contract": "vault-c18", "sourcePath": tpl_repo_rel, "bodyMd": tpl_text}
        )
        reject_raw_interrogation_payload(
            [{"recordId": "tpl-list-ok", "contract": "vault-c18", "bodyMd": tpl_text}],
            source_path=tpl_rel,
        )

        # Other _templates paths and spoofed allowlisted template payloads MUST be rejected
        for bad_tpl in (
            "evil/_templates/decision-register.md",
            "vault/template/_templates/other.md",
            "vault/template/_templates/intake.json",
        ):
            with self.subTest(bad_tpl=bad_tpl):
                self.assertTrue(_is_forbidden_interrogation_path(bad_tpl))
                with self.assertRaises(C36Error) as ctx:
                    reject_raw_interrogation_payload({"ok": True}, source_path=bad_tpl)
                self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")

        for spoof_label, spoof_args in (
            ("spoofed-body", ({"recordId": "tpl-spoof", "contract": "vault-c18", "sourcePath": tpl_rel, "bodyMd": "real secret decisions"}, None)),
            ("spoofed-repo-body", ({"recordId": "tpl-spoof-2", "contract": "vault-c18", "sourcePath": tpl_repo_rel, "bodyMd": "real secret decisions"}, None)),
            ("valid-body-plus-sensitive-summary", ({"recordId": "tpl-smuggle", "contract": "vault-c18", "sourcePath": tpl_rel, "bodyMd": tpl_text, "summary": "SENSITIVE decision summary"}, None)),
            ("missing-body", ({"recordId": "tpl-missing", "contract": "vault-c18", "sourcePath": tpl_rel}, None)),
            ("spoofed-source-path-arg", ({"ok": True}, tpl_rel)),
            ("list-empty-source-path-arg", ([], tpl_rel)),
            ("list-spoofed-item-source-path-arg", ([{"ok": True}], tpl_rel)),
            ("list-spoofed-body-source-path-arg", ([{"recordId": "tpl-list-spoof", "bodyMd": "spoofed"}], tpl_rel)),
        ):
            with self.subTest(spoof=spoof_label):
                with self.assertRaises(C36Error) as ctx:
                    reject_raw_interrogation_payload(spoof_args[0], source_path=spoof_args[1])
                self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")

        # Benign keys ("cohorts", "workingHours") and clean "notes"/"rawTags"/"rawError" are allowed
        reject_raw_interrogation_payload({"cohorts": [], "workingHours": "08:00-17:00", "notes": "clean", "rawTags": "env=dev", "rawError": ""})

        # Case-insensitive salt substring in notes/rawTags/rawError and deep nesting (>64) are rejected
        for label, bad_obj in (
            ("notes-salt", {"notes": "leaked EVIdenceSaltHex=0011"}),
            ("rawTags-salt", {"rawTags": "evidenceSaltHex"}),
            ("rawError-salt", {"rawError": "trace evidenceSaltHex"}),
            ("source_path", {"source_path": "decisions/decision-register.md"}),
        ):
            with self.subTest(extra=label):
                with self.assertRaises(C36Error) as ctx:
                    reject_raw_interrogation_payload(bad_obj)
                self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")

        deep: dict = {}
        cur = deep
        for _ in range(70):
            nxt: dict = {}
            cur["nested"] = nxt
            cur = nxt
        with self.assertRaises(C36Error) as ctx:
            reject_raw_interrogation_payload(deep)
        self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")

        # Also verify build_snapshot rejects raw artifacts placed into vault_records or findings
        with tempfile.TemporaryDirectory() as td:
            for label, vr in (
                ("vault-decision-register-md", {"recordId": "dec-reg-1", "contract": "vault-c18", "sourcePath": "decisions/decision-register.md", "bodyMd": "raw"}),
                ("vault-intake-json", {"recordId": "intake-1", "contract": "vault-c18", "sourcePath": "intake.json", "bodyMd": "raw"}),
                ("vault-salt-hex", {"recordId": "sess-1", "contract": "vault-c18", "sourcePath": "approved/sess.md", "bodyMd": "evidenceSaltHex=0011"}),
                ("vault-template-spoof", {"recordId": "tpl-1", "contract": "vault-c18", "sourcePath": tpl_rel, "bodyMd": "spoofed template body"}),
            ):
                with self.subTest(build_snapshot=label):
                    bad_inputs = _make_inputs(self.golden, "snapBase")
                    bad_inputs.vault_records.append(vr)
                    with self.assertRaises(C36Error) as ctx:
                        build_snapshot(
                            Path(td) / label,
                            bad_inputs,
                            privacy_mode="redacted",
                            hmac_secret=self.hmac_secret,
                            mac_key=self.mac_key,
                            reserve_bytes=0,
                        )
                    self.assertEqual(ctx.exception.error_code, "RAW_INTERROGATION_ARTIFACT")

    def test_t6_schema_version_gate_rejects_pre_change_snapshots(self) -> None:
        red_db = Path(self.snaps["snapTarget"]["snapshotDir"]) / "estate.sqlite"
        raw_conn = sqlite3.connect(str(red_db))
        try:
            ver_meta = raw_conn.execute("SELECT value FROM meta WHERE key = 'dbSchemaVersion'").fetchone()
            self.assertEqual(ver_meta[0], "3")
            user_ver = raw_conn.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(user_ver, 3)
        finally:
            raw_conn.close()

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "old-root"
            built = build_snapshot(
                root,
                _make_inputs(self.golden, "snapBase"),
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                reserve_bytes=0,
            )
            snap_dir = Path(built["snapshotDir"])
            db_path = snap_dir / "estate.sqlite"
            man_path = snap_dir / "manifest.json"
            mac_path = snap_dir / "manifest.mac"

            # Simulate a pre-change v1 snapshot (no dbSchemaVersion in meta, older findings_c21 columns)
            conn = sqlite3.connect(str(db_path))
            try:
                conn.execute("DELETE FROM meta WHERE key = 'dbSchemaVersion'")
                conn.execute("ALTER TABLE findings_c21 RENAME TO findings_c21_v2")
                conn.execute(
                    "CREATE TABLE findings_c21 (rowId INTEGER PRIMARY KEY AUTOINCREMENT, checkId TEXT NOT NULL, "
                    "hostPoolId TEXT, pillar TEXT NOT NULL, plane TEXT, severity TEXT NOT NULL, severityRank INTEGER NOT NULL, "
                    "outcome TEXT NOT NULL, subjectCount INTEGER NOT NULL, input_provenance TEXT NOT NULL, "
                    "provenance TEXT NOT NULL, source_privacy_class TEXT NOT NULL)"
                )
                conn.execute("DROP TABLE finding_subjects_c21")
                conn.commit()
            finally:
                conn.close()

            new_sha = sha256_file(db_path)
            man = json.loads(man_path.read_text(encoding="utf-8"))
            man["dbSha256"] = new_sha
            man["dbSizeBytes"] = db_path.stat().st_size
            man["totalFootprintBytes"] = man["dbSizeBytes"] + len(man_path.read_bytes())
            man_path.write_text(json.dumps(man, indent=2, sort_keys=True), encoding="utf-8")
            mac_path.write_text(compute_current_mac(man, self.mac_key) + "\n", encoding="ascii")
            write_current_pointer(
                root,
                snapshot_id=man["snapshotId"],
                db_sha256=new_sha,
                generation=built["generation"],
                estate_id=man["estateId"],
                privacy_mode="redacted",
                mac_key=self.mac_key,
            )

            with self.assertRaises(C36Error) as ctx:
                open_readonly_sqlite(db_path, expected_mode="redacted", expected_sha256=new_sha, verify_sha_once=False)
            self.assertEqual(ctx.exception.error_code, "INCOMPATIBLE_SCHEMA_VERSION")

            q_res = query_estate(root, "v_host_pools", mac_key=self.mac_key)
            self.assertEqual(q_res["status"], "error")
            self.assertEqual(q_res["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

            e_res = explain_entity(root, self.golden["fixtures"]["hostPools"][0]["hostPoolId"], mac_key=self.mac_key)
            self.assertEqual(e_res["status"], "error")
            self.assertEqual(e_res["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

            # Also verify legacy v2 redacted DB and v3 redacted DB with leaked body_md or docs_fts prose fail closed.
            for mut_label, sql_stmt in (
                ("legacy-v2", "UPDATE meta SET value = '2' WHERE key = 'dbSchemaVersion'; PRAGMA user_version = 2;"),
                ("user-version-2", "PRAGMA user_version = 2;"),
                ("leaked-body-md-c18", "UPDATE vault_records SET body_md = 'leaked secret prose' WHERE contract = 'vault-c18';"),
                ("leaked-body-md-raid", "UPDATE vault_records SET body_md = 'leaked raid prose' WHERE contract = 'vault-raid';"),
                ("leaked-body-md-runbook", "UPDATE vault_records SET body_md = 'leaked rb prose' WHERE contract = 'vault-runbook';"),
                ("leaked-fts-joined", "UPDATE docs_fts SET body = 'leaked joined prose' WHERE scope = 'vault';"),
                ("leaked-fts-prose", "INSERT INTO docs_fts (doc_id, scope, entity_id, provenance, privacy_mode, title, body) VALUES ('dec-004', 'vault', '', 'approved', 'redacted', 'dec-004 decision', 'leaked secret prose');"),
                (
                    "unlisted-contract-vault-episode",
                    (
                        "INSERT INTO vault_records (recordId, contract, recordType, entityId, severity, severityRank, status, provenance, body_md, assess_refs_json) "
                        "VALUES ('ep-leak-01', 'vault-episode', 'episode', '', NULL, 3, 'accepted', 'approved', 'leaked episode body', '[]'); "
                        "INSERT INTO docs_fts (doc_id, scope, entity_id, provenance, privacy_mode, title, body) "
                        "VALUES ('ep-leak-01', 'vault', '', 'approved', 'redacted', 'ep-leak-01 episode', 'leaked episode body');"
                    ),
                ),
                ("leaked-fts-title", "UPDATE docs_fts SET title = title || ' SENSITIVE_TITLE_CANARY' WHERE scope = 'vault';"),
            ):
                with self.subTest(mut=mut_label):
                    mut_root = Path(td) / f"mut-{mut_label}"
                    mut_built = build_snapshot(
                        mut_root,
                        _make_inputs(self.golden, "snapBase"),
                        privacy_mode="redacted",
                        hmac_secret=self.hmac_secret,
                        mac_key=self.mac_key,
                        reserve_bytes=0,
                    )
                    mut_snap_dir = Path(mut_built["snapshotDir"])
                    mut_db = mut_snap_dir / "estate.sqlite"
                    mconn = sqlite3.connect(str(mut_db))
                    try:
                        mconn.executescript(sql_stmt)
                        mconn.commit()
                    finally:
                        mconn.close()
                    msha = sha256_file(mut_db)
                    mut_man_path = mut_snap_dir / "manifest.json"
                    mut_man = json.loads(mut_man_path.read_text(encoding="utf-8"))
                    mut_man["dbSha256"] = msha
                    mut_man["dbSizeBytes"] = mut_db.stat().st_size
                    mut_man["totalFootprintBytes"] = mut_man["dbSizeBytes"] + len(mut_man_path.read_bytes())
                    mut_man_path.write_text(json.dumps(mut_man, indent=2, sort_keys=True), encoding="utf-8")
                    (mut_snap_dir / "manifest.mac").write_text(
                        compute_current_mac(mut_man, self.mac_key) + "\n", encoding="ascii"
                    )
                    write_current_pointer(
                        mut_root,
                        snapshot_id=mut_man["snapshotId"],
                        db_sha256=msha,
                        generation=mut_built["generation"],
                        estate_id=mut_man["estateId"],
                        privacy_mode="redacted",
                        mac_key=self.mac_key,
                    )
                    with self.assertRaises(C36Error) as mctx:
                        open_readonly_sqlite(mut_db, expected_mode="redacted", expected_sha256=msha, verify_sha_once=False)
                    self.assertEqual(mctx.exception.error_code, "INCOMPATIBLE_SCHEMA_VERSION")
                    s_res = search_knowledge(mut_root, "dec", ["vault"], mac_key=self.mac_key)
                    self.assertEqual(s_res["status"], "error")
                    self.assertEqual(s_res["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

    def test_t6_snapshot_mac_tamper_and_missing_rejected(self) -> None:
        base_sid = self.snaps["snapBase"]["manifest"]["snapshotId"]
        tgt_sid = self.snaps["snapTarget"]["manifest"]["snapshotId"]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "mac-root"
            build_snapshot(
                root,
                _make_inputs(self.golden, "snapBase"),
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                reserve_bytes=0,
            )
            build_snapshot(
                root,
                _make_inputs(self.golden, "snapTarget"),
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                reserve_bytes=0,
            )
            # Missing mac_key on explicit snapshot_id (_resolve_snapshot) fails closed across query APIs.
            hp_id = self.golden["fixtures"]["hostPools"][0]["hostPoolId"]
            for op_name, op_res in (
                ("query_estate", query_estate(root, "v_host_pools", snapshot_id=base_sid)),
                ("search_knowledge", search_knowledge(root, "pool", ["assess"], snapshot_id=base_sid)),
                ("explain_entity", explain_entity(root, hp_id, snapshot_id=base_sid)),
                ("diff_snapshots", diff_snapshots(root, base_sid, tgt_sid)),
            ):
                with self.subTest(missing_mac_key=op_name):
                    self.assertEqual(op_res["status"], "error")
                    self.assertEqual(op_res["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

            # Tampered manifest.mac fails closed even if catalog.sqlite matches dbSha256.
            mac_file = root / "snapshots" / base_sid / "manifest.mac"
            mac_file.write_text(("0" * 64) + "\n", encoding="ascii")
            for op_name, op_res in (
                ("query_estate", query_estate(root, "v_host_pools", snapshot_id=base_sid, mac_key=self.mac_key)),
                ("search_knowledge", search_knowledge(root, "pool", ["assess"], snapshot_id=base_sid, mac_key=self.mac_key)),
                ("explain_entity", explain_entity(root, hp_id, snapshot_id=base_sid, mac_key=self.mac_key)),
                ("diff_snapshots", diff_snapshots(root, base_sid, tgt_sid, mac_key=self.mac_key)),
            ):
                with self.subTest(tampered_mac=op_name):
                    self.assertEqual(op_res["status"], "error")
                    self.assertEqual(op_res["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

            # Missing manifest.mac fails closed.
            mac_file.unlink()
            for op_name, op_res in (
                ("query_estate", query_estate(root, "v_host_pools", snapshot_id=base_sid, mac_key=self.mac_key)),
                ("diff_snapshots", diff_snapshots(root, base_sid, tgt_sid, mac_key=self.mac_key)),
            ):
                with self.subTest(missing_mac_file=op_name):
                    self.assertEqual(op_res["status"], "error")
                    self.assertEqual(op_res["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

            # Cross-snapshot authenticated bundle substitution: copying signed S1/{manifest.json, manifest.mac, estate.sqlite}
            # into S2/ must fail closed due to manifest.snapshotId != S2.
            sub_root = Path(td) / "sub-root"
            build_snapshot(
                sub_root,
                _make_inputs(self.golden, "snapBase"),
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                reserve_bytes=0,
            )
            build_snapshot(
                sub_root,
                _make_inputs(self.golden, "snapTarget"),
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                reserve_bytes=0,
            )
            s1_dir = sub_root / "snapshots" / base_sid
            s2_dir = sub_root / "snapshots" / tgt_sid
            for fname in ("manifest.json", "manifest.mac", "estate.sqlite"):
                shutil.copy2(s1_dir / fname, s2_dir / fname)

            q_sub = query_estate(sub_root, "v_host_pools", snapshot_id=tgt_sid, mac_key=self.mac_key)
            self.assertEqual(q_sub["status"], "error")
            self.assertEqual(q_sub["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

            d_sub = diff_snapshots(sub_root, base_sid, tgt_sid, mac_key=self.mac_key)
            self.assertEqual(d_sub["status"], "error")
            self.assertEqual(d_sub["errorCode"], "INCOMPATIBLE_SCHEMA_VERSION")

    def test_t6_epistemic_input_provenance_fail_closed_and_c21_validation(self) -> None:
        base_report = {
            "schema": "avd-assessment/v2",
            "estate": "est-01234567",
            "generatedUtc": "2026-12-24T12:00:00Z",
            "producer": {"name": "avd_current_state_facts.ps1", "version": "1.0.0"},
            "method": {"version": 1, "commit": "a" * 40, "sha256": "b" * 64, "factRegister": 1},
            "inputs": {"facts": {"generatedUtc": "2026-12-24T11:00:00Z", "sha256": "e" * 64}, "intake": None},
            "results": [],
            "pillars": [],
            "decisions": [],
        }

        # Fail-closed inputProvenance inference cases
        for label, bad_row in (
            ("empty-facts", {"check": "asm-test-1", "outcome": "pass", "facts": [], "subjects": []}),
            ("untagged-intake", {"check": "asm-test-2", "outcome": "pass", "facts": ["intake.residency"], "subjects": []}),
            ("unknown-prefix", {"check": "asm-test-3", "outcome": "pass", "facts": ["custom.foo"], "subjects": []}),
            ("invalid-type", {"check": "asm-test-4", "outcome": "pass", "inputProvenance": 123, "facts": ["c11.a"], "subjects": []}),
            ("invalid-enum", {"check": "asm-test-5", "outcome": "pass", "inputProvenance": "guessed", "facts": ["c11.a"], "subjects": []}),
            ("invalid-outcome", {"check": "asm-test-6", "outcome": "bogus", "inputProvenance": "observed", "facts": ["c11.a"], "subjects": []}),
            ("invalid-reason", {"check": "asm-test-7", "outcome": "not-applicable", "reason": "arbitrary", "inputProvenance": "observed", "facts": ["c11.a"], "subjects": []}),
        ):
            with self.subTest(bad_row=label):
                rep = dict(base_report, results=[bad_row])
                with self.assertRaises(C36Error) as ctx:
                    ingest_c21_assessment(rep)
                self.assertEqual(ctx.exception.error_code, "INCOMPATIBLE_SCHEMA_VERSION")

        # Non-list results, trailing-newline sha256, and invalid interrogation enums fail closed
        for label, mut in (
            ("results-not-list", {"results": {"bad": 1}}),
            ("newline-sha", {"assessmentScopeDigest": "sha256:" + ("a" * 64) + "\n"}),
            ("bad-interr-status", {"interrogation": {"ruleSetSha256": "sha256:" + ("a" * 64), "designFingerprint": "sha256:" + ("b" * 64), "status": "bogus", "costGuardOutcome": "unknown"}}),
            ("bad-cost-guard", {"interrogation": {"ruleSetSha256": "sha256:" + ("a" * 64), "designFingerprint": "sha256:" + ("b" * 64), "status": "aligned", "costGuardOutcome": "maybe"}}),
        ):
            with self.subTest(bad_top=label):
                rep = dict(base_report, **mut)
                with self.assertRaises(C36Error):
                    ingest_c21_assessment(rep)

        # Valid inference from c11.* and c11.* + intake.*
        ok_rep = dict(
            base_report,
            results=[
                {"check": "asm-obs-only", "outcome": "pass", "facts": ["c11.hostPool.type"], "subjects": []},
                {"check": "asm-mix-only", "outcome": "pass", "facts": ["c11.hostPool.type", "intake.residency"], "subjects": []},
            ],
        )
        out = ingest_c21_assessment(ok_rep)
        self.assertEqual([r["inputProvenance"] for r in out["findings"]], ["observed", "mixed"])
        self.assertEqual([r["severityRank"] for r in out["findings"]], [2, 2])

    def test_t6_multi_subject_isolation_and_c21_metadata_persistence(self) -> None:
        rule_sha = "sha256:" + ("a" * 64)
        design_fp = "sha256:" + ("c" * 64)
        scope_dig = "sha256:" + ("d" * 64)
        hp_a = "hp-a1b2c3d4"
        hp_b = "hp-b2c3d4e5"
        sub_x = "sub-11223344"

        c21_report = {
            "schema": "avd-assessment/v2",
            "estate": "est-01234567",
            "generatedUtc": "2026-12-24T12:00:00Z",
            "producer": {"name": "avd_current_state_facts.ps1", "version": "1.0.0"},
            "method": {"version": 1, "commit": "a" * 40, "sha256": "b" * 64, "factRegister": 1},
            "inputs": {
                "facts": {"generatedUtc": "2026-12-24T11:00:00Z", "sha256": "e" * 64},
                "intake": {"answeredOn": "2026-12-24", "sha256": "f" * 64},
            },
            "results": [
                {
                    "check": "asm-single-pool-a",
                    "plane": "azure",
                    "outcome": "gap",
                    "inputProvenance": "observed",
                    "facts": ["c11.hostPool.sessionHosts.total"],
                    "subjects": [{"id": hp_a, "outcome": "gap"}],
                },
                {
                    "check": "asm-multi-pool-split",
                    "plane": "azure",
                    "outcome": "gap",
                    "inputProvenance": "observed",
                    "facts": ["c11.hostPool.type"],
                    "subjects": [{"id": hp_a, "outcome": "gap"}, {"id": hp_b, "outcome": "pass"}],
                },
                {
                    "check": "asm-sub-only-gap",
                    "plane": "azure",
                    "outcome": "not-applicable",
                    "reason": "waived",
                    "inputProvenance": "declared-confirmed",
                    "facts": ["intake.waivers"],
                    "subjects": [{"id": sub_x, "outcome": "not-applicable"}],
                },
                {
                    "check": "asm-estate-wide-warn",
                    "plane": "entra",
                    "outcome": "warn",
                    "inputProvenance": "observed",
                    "facts": ["c11.entra.sso"],
                    "subjects": [{"id": "est-01234567", "outcome": "warn"}],
                },
            ],
            "pillars": [{"pillar": "security", "checks": 4, "assessed": 3, "score": 0.5, "coverage": 1.0}],
            "decisions": [{"decision": "identity", "readiness": "decidable-with-intake", "status": "supported"}],
            "assessmentScopeDigest": scope_dig,
            "interrogation": {
                "ruleSetSha256": rule_sha,
                "designFingerprint": design_fp,
                "status": "blocked",
                "costGuardOutcome": "positive",
            },
        }
        ingested = ingest_c21_assessment(
            c21_report,
            pillar_map={
                "asm-single-pool-a": "reliability",
                "asm-multi-pool-split": "reliability",
                "asm-sub-only-gap": "security",
                "asm-estate-wide-warn": "security",
            },
            severity_map={
                "asm-single-pool-a": ("high", 1),
                "asm-multi-pool-split": ("high", 1),
                "asm-sub-only-gap": ("high", 1),
                "asm-estate-wide-warn": ("medium", 2),
            },
        )
        self.assertEqual([f["scopeKind"] for f in ingested["findings"]], ["host-pool", "multi-subject", "other", "estate"])

        fx = self.golden["fixtures"]
        snap = fx["snapshots"][0]
        pools = [
            {
                "hostPoolId": hp_a,
                "region": "eastus",
                "poolType": "pooled",
                "loadBalancer": "breadth-first",
                "vmSku": "Standard_D4s_v5",
                "sessionHostCount": 4,
                "maxSessionLimit": 12,
                "drainModeCount": 0,
            },
            {
                "hostPoolId": hp_b,
                "region": "westus2",
                "poolType": "pooled",
                "loadBalancer": "depth-first",
                "vmSku": "Standard_D4s_v5",
                "sessionHostCount": 4,
                "maxSessionLimit": 12,
                "drainModeCount": 0,
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "redacted"
            inputs = BuildInputs(
                estate_id=fx["estateId"],
                collection_scope=snap["collectionScope"],
                coverage="complete",
                collection_status="complete",
                assess_pin=snap["assessPin"],
                captured_utc="2026-12-24T12:00:00Z",
                generated_utc="2026-12-24T12:00:00Z",
                snapshot_id="20261224T120000Z-000000000020",
                host_pools=pools,
                findings=ingested["findings"],
                pipeline_verified_contracts={"C11", "C21"},
                assessment_scope_digest=ingested["assessment_scope_digest"],
                c21_interrogation=ingested["c21_interrogation"],
            )
            built = build_snapshot(
                root,
                inputs,
                privacy_mode="redacted",
                hmac_secret=self.hmac_secret,
                mac_key=self.mac_key,
                export_cards=True,
                reserve_bytes=0,
            )

            hp_q = query_estate(root, "v_host_pools", mac_key=self.mac_key)
            self.assertEqual(hp_q["status"], "ok")
            cols = hp_q["data"]["columns"]
            reg_idx = cols.index("region")
            hp_idx = cols.index("hostPoolId")
            hi_idx = cols.index("highFindingCount")
            med_idx = cols.index("mediumFindingCount")
            by_region = {r[reg_idx]: r for r in hp_q["data"]["rows"]}
            pseudo_a = by_region["eastus"][hp_idx]
            pseudo_b = by_region["westus2"][hp_idx]
            self.assertNotEqual(pseudo_a, hp_a)
            self.assertNotEqual(pseudo_b, hp_b)
            self.assertEqual(by_region["eastus"][hi_idx], 2)
            self.assertEqual(by_region["eastus"][med_idx], 1)
            # Pool B was 'pass' on multi-subject and unrelated to pool-a / sub-x -> highFindingCount == 0!
            self.assertEqual(by_region["westus2"][hi_idx], 0)
            self.assertEqual(by_region["westus2"][med_idx], 1)

            exp_a = explain_entity(root, pseudo_a, section="findings", mac_key=self.mac_key)
            self.assertEqual(
                {it["checkId"] for it in exp_a["data"]["sections"]["findings"]["items"]},
                {"asm-single-pool-a", "asm-multi-pool-split", "asm-estate-wide-warn"},
            )
            for it in exp_a["data"]["sections"]["findings"]["items"]:
                self.assertEqual(it["interrogation_status"], "blocked")
                self.assertEqual(it["cost_guard_outcome"], "positive")

            exp_b = explain_entity(root, pseudo_b, section="findings", mac_key=self.mac_key)
            self.assertEqual(
                {it["checkId"] for it in exp_b["data"]["sections"]["findings"]["items"]},
                {"asm-multi-pool-split", "asm-estate-wide-warn"},
            )

            # Verify redacted cards contain only matching findings and zero raw 8-hex IDs
            card_b = (Path(built["snapshotDir"]) / "cards" / "host-pool" / f"{pseudo_b}.md").read_text(encoding="utf-8")
            self.assertIn("asm-multi-pool-split", card_b)
            self.assertIn("asm-estate-wide-warn", card_b)
            self.assertNotIn("asm-single-pool-a", card_b)
            self.assertNotIn("asm-sub-only-gap", card_b)
            self.assertNotIn(hp_a, card_b)
            self.assertNotIn(hp_b, card_b)
            self.assertNotIn(sub_x, card_b)


if __name__ == "__main__":
    unittest.main()
