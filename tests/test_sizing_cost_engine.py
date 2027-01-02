"""Comprehensive unit tests for scripts.sizing_cost_engine (ADR 0074 Wave 1 Track B).

Self-contained synthetic catalog fixtures only (zero external files/network).
Pure Python 3 standard library only (Guardrail 6).
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.sizing_cost_engine import (
    CANONICAL_RULE_IDS,
    FOR_PRESETS,
    SOVEREIGN_VERIFY_NOTICE,
    VALID_TARGETS,
    BoundedJsonError,
    CatalogIntegrityError,
    OverrideEgressError,
    OverridePathError,
    PricingError,
    StaleCatalogError,
    aggregate_regional_quota,
    apply_k_anonymity_and_complementary_suppression,
    build_byo_deployer_handoff,
    build_win365_handoff,
    build_workload_plan,
    calculate_win365_license_count,
    compute_cost_per_user_hour,
    compute_five_models,
    compute_for_standing_landing_zone,
    compute_layer_d,
    compute_plan_fingerprint,
    enforce_export_policy,
    evaluate_ux_gate,
    extract_interrogation_rate_snapshot,
    from_cents,
    generate_salted_cohort_id,
    jcs_dumps,
    load_bounded_json,
    load_pricing_overrides,
    map_cloud_environment,
    normalize_nfc,
    resolve_meter,
    round_half_away,
    round_unit_hour,
    round_usd,
    select_os_disk,
    select_stage3_pareto_and_recommendation,
    select_storage_tier,
    simulate_autoscale_schedule,
    size_profile_storage,
    size_vm_sku,
    stage1_eliminate_targets,
    strip_override_dollars,
    to_cents,
    validate_safe_number,
    verify_and_load_catalog,
)
from scripts.sizing_cost_engine.__main__ import main as cli_main
from scripts.sizing_cost_engine.placement import _build_win365_candidate


def _m(val: float, unit: str = "perHour", sem: str = "hourly") -> dict:
    return {"value": val, "billingUnit": unit, "priceSemantics": sem}


def _unavail(reason: str = "not-published") -> dict:
    return {"status": "unavailable", "reason": reason}


def _quote(reason: str = "quote-required") -> dict:
    return {"status": "quote-required", "reason": reason}


def _make_synthetic_catalog() -> dict:
    return {
        "schema": "avd-pricing-catalog/v1",
        "catalogVersion": "1.0.0",
        "pricedAtUtc": "2026-12-01T00:00:00Z",
        "snapshotWarnDays": 30,
        "livePriceTtlMinutes": 60,
        "currencyCode": "USD",
        "hoursPerMonthAnnualized": 730,
        "hoursPerMonthCeiling": 744,
        "interrogationDefaults": {
            "activeHoursPerMonth": 180,
            "pooledSessionsPerHost": 24,
            "pooledMinHosts": 2,
            "pooledHeadroomRatio": 0.2,
            "profileBaseGibPerUser": 30,
            "profilePackingFactor": 1.25,
            "filesV1MinGib": 100,
        },
        "regions": {
            "commercial:eastus2": {
                "vms": {
                    "Standard_D4ads_v5": {
                        "vcpu": 4,
                        "memoryGiB": 16,
                        "tempDiskGiB": 150,
                        "cacheDiskGiB": 150,
                        "quotaFamily": "standardDADSv5Family",
                        "ephemeralOsEligible": True,
                        "gpuCount": 0,
                        "gpuVramGiB": 0,
                        "gridIncludedMaxUsers": 0,
                        "ahbHourly": _m(0.192),
                        "windowsPaygHourly": _m(0.376),
                        "sp1yHourly": _m(0.132),
                        "sp3yHourly": _m(0.092),
                        "ri1yTotal": _m(1051.20, "perTermUpfront", "upfront-total"),
                        "ri3yTotal": _m(1997.28, "perTermUpfront", "upfront-total"),
                    },
                    "Standard_D8ads_v5": {
                        "vcpu": 8,
                        "memoryGiB": 32,
                        "tempDiskGiB": 300,
                        "cacheDiskGiB": 300,
                        "quotaFamily": "standardDADSv5Family",
                        "ephemeralOsEligible": True,
                        "gpuCount": 0,
                        "gpuVramGiB": 0,
                        "gridIncludedMaxUsers": 0,
                        "ahbHourly": _m(0.384),
                        "windowsPaygHourly": _m(0.752),
                        "sp1yHourly": _m(0.265),
                        "sp3yHourly": _m(0.184),
                        "ri1yTotal": _m(2102.40, "perTermUpfront", "upfront-total"),
                        "ri3yTotal": _m(3994.56, "perTermUpfront", "upfront-total"),
                    },
                    "Standard_D48as_v5": {
                        "vcpu": 48,
                        "memoryGiB": 192,
                        "tempDiskGiB": 0,
                        "cacheDiskGiB": 0,
                        "quotaFamily": "standardDASv5Family",
                        "ephemeralOsEligible": False,
                        "gpuCount": 0,
                        "gpuVramGiB": 0,
                        "gridIncludedMaxUsers": 0,
                        "ahbHourly": _m(2.304),
                        "windowsPaygHourly": _m(4.512),
                        "sp1yHourly": _m(1.59),
                        "sp3yHourly": _m(1.104),
                        "ri1yTotal": _unavail("sku-no-ri"),
                        "ri3yTotal": _unavail("sku-no-ri"),
                    },
                    "Standard_NV36ads_A10_v5": {
                        "vcpu": 36,
                        "memoryGiB": 440,
                        "tempDiskGiB": 0,
                        "cacheDiskGiB": 0,
                        "quotaFamily": "standardNVADSA10v5Family",
                        "ephemeralOsEligible": False,
                        "gpuCount": 1,
                        "gpuVramGiB": 24,
                        "gridIncludedMaxUsers": 25,
                        "ahbHourly": _m(3.456),
                        "windowsPaygHourly": _m(5.112),
                        "sp1yHourly": _m(2.50),
                        "sp3yHourly": _m(1.80),
                        "ri1yTotal": _m(19710.00, "perTermUpfront", "upfront-total"),
                        "ri3yTotal": _m(39420.00, "perTermUpfront", "upfront-total"),
                    },
                },
                "osDisksMonthly": {
                    "P6_LRS": _m(9.86, "perMonth", "monthly"),
                    "P10_LRS": _m(19.71, "perMonth", "monthly"),
                    "P15_LRS": _m(38.02, "perMonth", "monthly"),
                    "E10_LRS": _m(9.60, "perMonth", "monthly"),
                },
                "profileStorage": {
                    "filesPremiumV1Lrs": {
                        "gibMonthUsd": _m(0.16, "perMonth", "monthly"),
                        "minGiB": 100,
                        "maxPoolGiB": 102400,
                        "maxShareIops": 100000,
                        "packIops": 80000,
                    },
                    "filesProvisionedV2SsdLrs": {
                        "gibHourUsd": _m(0.0002),
                        "iopsHourUsd": _m(0.00002),
                        "throughputMibpsHourUsd": _m(0.00008),
                        "minGiB": 32,
                        "freeIopsBase": 3000,
                        "freeIopsPerGiB": 0,
                        "freeThroughputBaseMibps": 100,
                        "freeThroughputPerGiBMibps": 0,
                    },
                    "filesProvisionedV2HddLrs": {
                        "gibHourUsd": _m(0.00005),
                        "iopsHourUsd": _m(0.00001),
                        "throughputMibpsHourUsd": _m(0.00004),
                        "minGiB": 32,
                        "freeIopsBase": 0,
                        "freeIopsPerGiB": 0,
                        "freeThroughputBaseMibps": 0,
                        "freeThroughputPerGiBMibps": 0,
                    },
                    "anf": {
                        "standard": _m(0.000202, "perHour", "hourly"),
                        "premium": _m(0.000404, "perHour", "hourly"),
                        "learnMinPoolTiB": 1,
                        "federalAvdTemplateFloorTiB": 4,
                    },
                },
                "networkAndStanding": {
                    "firewallStandardHourly": _m(1.25),
                    "firewallPremiumHourly": _m(1.75),
                    "privateEndpointHourly": _m(0.01),
                    "privateDnsZoneMonthly": _m(0.50, "perMonth", "monthly"),
                    "bastionStandardHourly": _m(0.29),
                    "defenderForServersHourly": _m(0.02),
                    "defenderForServersP2MdatpHourly": _m(0.0137),
                    "logAnalyticsIngestionPerGb": _m(2.76, "perMonth", "monthly"),
                    "sentinelIngestionPerGb": _m(5.22, "perMonth", "monthly"),
                    "natGatewayHourly": _m(0.045),
                    "publicIpStaticHourly": _m(0.005),
                },
                "windows365Monthly": {
                    "enterprise": {"4vcpu_16gb_128gb": _m(41.00, "perMonth", "monthly")},
                    "flexDedicated": {"4vcpu_16gb_128gb": _m(103.00, "perMonth", "monthly")},
                    "flexShared": {"4vcpu_16gb_128gb": _m(62.00, "perMonth", "monthly")},
                    "reserve": {"4vcpu_16gb_128gb": _m(12.00, "perMonth", "monthly")},
                },
                "externalUserAccessMonthly": {
                    "appsOnly": _m(5.50, "perMonth", "monthly"),
                    "desktopsAndApps": _m(10.00, "perMonth", "monthly"),
                },
            },
            "usgov:usgovvirginia": {
                "vms": {
                    "Standard_D8ads_v5": {
                        "vcpu": 8,
                        "memoryGiB": 32,
                        "tempDiskGiB": 300,
                        "cacheDiskGiB": 300,
                        "quotaFamily": "standardDADSv5Family",
                        "ephemeralOsEligible": False,
                        "gpuCount": 0,
                        "gpuVramGiB": 0,
                        "gridIncludedMaxUsers": 0,
                        "ahbHourly": _m(0.45),
                        "windowsPaygHourly": _m(0.82),
                        "sp1yHourly": _unavail("usgov-savings-plan-not-published"),
                        "sp3yHourly": _unavail("usgov-savings-plan-not-published"),
                        "ri1yTotal": _m(2628.00, "perTermUpfront", "upfront-total"),
                        "ri3yTotal": _unavail("sku-no-ri"),
                    }
                },
                "osDisksMonthly": {"P10_LRS": _m(22.00, "perMonth", "monthly")},
                "profileStorage": {
                    "filesPremiumV1Lrs": {
                        "gibMonthUsd": _m(0.20, "perMonth", "monthly"),
                        "minGiB": 100,
                        "maxPoolGiB": 102400,
                        "maxShareIops": 100000,
                    }
                },
                "networkAndStanding": {
                    "firewallStandardHourly": _m(1.50),
                    "privateEndpointHourly": _m(0.012),
                    "privateDnsZoneMonthly": _m(0.60, "perMonth", "monthly"),
                    "bastionStandardHourly": _unavail("usgov-missing-bastion"),
                    "defenderForServersHourly": _m(0.02),
                    "logAnalyticsIngestionPerGb": _unavail("usgov-missing-la"),
                    "sentinelIngestionPerGb": _m(5.50, "perMonth", "monthly"),
                },
                "windows365Monthly": _quote("usgov-w365-quote-required"),
                "externalUserAccessMonthly": {
                    "appsOnly": _unavail("usgov-external-unavailable"),
                    "desktopsAndApps": _unavail("usgov-external-unavailable"),
                },
            },
        },
    }


def _write_catalog_and_lock(tmp_dir: Path, catalog: dict) -> tuple[Path, Path]:
    cat_path = tmp_dir / "retail-catalog.snapshot.json"
    lock_path = tmp_dir / "retail-catalog.lock.json"
    raw = (json.dumps(catalog, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    cat_path.write_bytes(raw)
    lock = {
        "schema": "avd-pricing-catalog-lock/v1",
        "catalogPath": str(cat_path.name),
        "catalogVersion": catalog["catalogVersion"],
        "pricedAtUtc": catalog["pricedAtUtc"],
        "rawLfSha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }
    lock_path.write_bytes((json.dumps(lock, indent=2) + "\n").encode("utf-8"))
    return cat_path, lock_path


class TestCanonicalAndBounds(unittest.TestCase):
    def test_half_away_from_zero_rounding(self) -> None:
        # Banker's rounding gives 1.00 / 2.00; ROUND_HALF_UP gives 1.01 / 2.01.
        self.assertEqual(float(round_half_away("0.5", 0)), 1.0)
        self.assertEqual(float(round_half_away("-0.5", 0)), -1.0)
        self.assertEqual(round_usd("1.005"), 1.01)
        self.assertEqual(round_usd("2.005"), 2.01)
        self.assertEqual(round_usd("-1.005"), -1.01)
        self.assertEqual(round_usd("12.345"), 12.35)
        self.assertEqual(round_unit_hour("0.01235"), 0.0124)
        self.assertEqual(round_unit_hour("-0.01235"), -0.0124)
        self.assertEqual(to_cents("10.005"), 1001)
        self.assertEqual(from_cents(1001), 10.01)

    def test_nfc_jcs_plan_fingerprint_determinism(self) -> None:
        # NFD 'e' + combining acute vs NFC 'e-acute' must produce identical JCS and fingerprint.
        plan_nfc = {
            "schema": "avd-workload-plan/v1",
            "note": "caf\u00e9",
            "cohorts": [{"userCount": 20, "cohortId": "a1b2c3d4"}],
            "planFingerprint": "sha256:" + "a" * 64,
        }
        plan_nfd = {
            "schema": "avd-workload-plan/v1",
            "note": "cafe\u0301",
            "cohorts": [
                {"userCount": 20, "cohortId": "a1b2c3d4"},
                {"userCount": 5, "cohortId": "hidden01"},
                {"userCount": 25, "cohortId": "sup00001", "_suppressed": True},
                {"userCount": 30, "cohortId": "sup00002", "suppressed": True},
            ],
            "planFingerprint": "sha256:" + "b" * 64,
        }
        self.assertEqual(
            normalize_nfc({"cafe\u0301": "cafe\u0301"}),
            {"caf\u00e9": "caf\u00e9"},
        )
        self.assertEqual(jcs_dumps({"z": 1, "a": "cafe\u0301"}), jcs_dumps({"a": "caf\u00e9", "z": 1}))
        self.assertEqual(compute_plan_fingerprint(plan_nfc), compute_plan_fingerprint(plan_nfd))

        # RFC 8785 UTF-16 code-unit sort order: \U00010000 (surrogate 0xD800) < \ue000 (BMP 0xE000)
        jcs_utf16 = jcs_dumps({"\ue000": 1, "\U00010000": 2, "\u20ac": 3, "a": 4})
        self.assertEqual(
            jcs_utf16,
            '{"a":4,"\u20ac":3,"\U00010000":2,"\ue000":1}'.encode("utf-8"),
        )
        self.assertEqual(jcs_dumps({"negZero": -0.0, "tiny": 1e-7}), b'{"negZero":0,"tiny":1e-7}')

    def test_numeric_guards_reject_invalid(self) -> None:
        for bad in (True, False, float("nan"), float("inf"), float("-inf"), 2**53, -(2**53)):
            with self.assertRaises((TypeError, ValueError)):
                validate_safe_number(bad)

    def test_k_anonymity_and_complementary_suppression(self) -> None:
        # Single suppressed + single remaining -> complementary suppression hides both.
        vis, has_sup = apply_k_anonymity_and_complementary_suppression(
            [{"userCount": 8}, {"userCount": 50}], k=10
        )
        self.assertEqual(vis, [])
        self.assertIs(has_sup, True)

        # Suppressed + 2 surviving -> 2 remain visible, boolean True (no count leaked).
        vis2, has_sup2 = apply_k_anonymity_and_complementary_suppression(
            [{"userCount": 8}, {"userCount": 25}, {"userCount": 40}], k=10
        )
        self.assertEqual(len(vis2), 2)
        self.assertIs(has_sup2, True)

        # All >= 10 -> all visible, False.
        vis3, has_sup3 = apply_k_anonymity_and_complementary_suppression(
            [{"userCount": 10}, {"userCount": 15}], k=10
        )
        self.assertEqual(len(vis3), 2)
        self.assertIs(has_sup3, False)

        # L3: non-finite (NaN, +Inf, -Inf), negative, and out-of-range ints (e.g. 10**400)
        # fail closed without OverflowError in both k-anonymity and compute_plan_fingerprint.
        for bad_count in (float("nan"), float("inf"), float("-inf"), -1, -5.5, 2**53, 10**400):
            vis_bad, sup_bad = apply_k_anonymity_and_complementary_suppression(
                [{"userCount": bad_count}, {"userCount": 25}, {"userCount": 40}], k=10
            )
            self.assertEqual(len(vis_bad), 2, bad_count)
            self.assertIs(sup_bad, True, bad_count)

            vis_bad_comp, sup_bad_comp = apply_k_anonymity_and_complementary_suppression(
                [{"userCount": bad_count}, {"userCount": 25}], k=10
            )
            self.assertEqual(vis_bad_comp, [], bad_count)
            self.assertIs(sup_bad_comp, True, bad_count)

            plan_base = {
                "schema": "avd-workload-plan/v1",
                "cohorts": [{"userCount": 25, "cohortId": "a1b2c3d4"}],
            }
            plan_with_bad = {
                "schema": "avd-workload-plan/v1",
                "cohorts": [
                    {"userCount": 25, "cohortId": "a1b2c3d4"},
                    {"userCount": bad_count, "cohortId": "bad00001"},
                ],
            }
            self.assertEqual(
                compute_plan_fingerprint(plan_base),
                compute_plan_fingerprint(plan_with_bad),
                bad_count,
            )

    def test_salted_cohort_id(self) -> None:
        cid1 = generate_salted_cohort_id("pool-alpha", salt_bytes=b"0123456789abcdef")
        cid2 = generate_salted_cohort_id("pool-alpha", salt_bytes=b"fedcba9876543210")
        self.assertEqual(len(cid1), 8)
        self.assertNotEqual(cid1, cid2)
        with self.assertRaises(ValueError):
            generate_salted_cohort_id("pool-alpha", salt_bytes=b"short")

    def test_bounded_json_rejects_attacks(self) -> None:
        # Oversized payload.
        with self.assertRaises(BoundedJsonError):
            load_bounded_json(b'{"a":"' + b"x" * 100 + b'"}', max_bytes=50)
        # Deep nesting.
        deep = (b"[" * 13) + b"1" + (b"]" * 13)
        with self.assertRaises(BoundedJsonError):
            load_bounded_json(deep, max_depth=12)
        # Duplicate keys.
        with self.assertRaises(BoundedJsonError):
            load_bounded_json(b'{"a": 1, "a": 2}')
        # Prototype / PS* keys.
        for bad_key in (b'{"__proto__": {}}', b'{"constructor": {}}', b'{"prototype": {}}', b'{"PSDrive": "C"}'):
            with self.assertRaises(BoundedJsonError):
                load_bounded_json(bad_key)
        # Non-finite constant.
        with self.assertRaises(BoundedJsonError):
            load_bounded_json(b'{"x": NaN}')

    def test_override_egress_guard(self) -> None:
        plan = {
            "schema": "avd-workload-plan/v1",
            "customOverridesApplied": True,
            "exportable": True,
            "cohorts": [{"costBreakdown": {"compute": 123.45}}],
        }
        # local-attach permits exportable=False with override dollar fields, whereas public-redacted rejects it.
        plan_local = enforce_export_policy(plan, export_mode="local-attach")
        self.assertIs(plan_local["exportable"], False)
        self.assertEqual(plan_local["exportMode"], "local-attach")

        plan_unexportable = {
            "schema": "avd-workload-plan/v1",
            "customOverridesApplied": False,
            "exportable": False,
            "estateSummary": {"pricedCompleteTotalUsd": 500.0},
        }
        with self.assertRaises(OverrideEgressError):
            enforce_export_policy(plan_unexportable, export_mode="public-redacted")

        with self.assertRaises(OverrideEgressError):
            enforce_export_policy(plan, export_mode="public-redacted")
        stripped = strip_override_dollars(plan)
        self.assertIs(stripped["exportable"], False)
        self.assertEqual(stripped["pricingBasis"], "local-override")
        checked = enforce_export_policy(stripped, export_mode="public-redacted")
        self.assertIs(checked["exportable"], False)

        # Cover all dollar-bearing keys and dollar-bearing prose fields.
        full_plan = {
            "schema": "avd-workload-plan/v1",
            "exportMode": "public-redacted",
            "exportable": False,
            "pricingCatalogSha256": "sha256:" + "0" * 64,
            "pricedAtUtc": "2026-12-28T00:00:00Z",
            "stalePriceSnapshot": False,
            "pricingBasis": "local-override",
            "customOverridesApplied": True,
            "hasSuppressedSmallCohorts": False,
            "cloudEnvironment": "commercial",
            "region": "eastus2",
            "inputConfidence": "observed",
            "tcoDisclosure": {
                "includedForPreset": "none",
                "includedLicensingLayer": False,
                "includedDualRunLayer": False,
                "includedPhysicalPcBaseline": False,
                "excludedMeters": [],
                "unknownMeters": [],
                "ceilingGateSeparate": True,
                "survivingCohortsOnly": True,
                "forStandingScope": "landing-zone-estate",
            },
            "cohorts": [
                {
                    "cohortId": "ab12cd34",
                    "personaId": "knowledge-worker",
                    "inputConfidence": "observed",
                    "regionalCapacityStatus": "available",
                    "eliminatedTargets": [],
                    "candidates": [
                        {
                            "candidateId": "avd-pooled:Standard_D4ads_v5",
                            "target": "avd-pooled",
                            "status": "priced",
                            "isParetoOptimal": True,
                            "opsOverheadTier": "azure-iaas-managed",
                            "costPerGoodUserHour": 0.03,
                            "costPerModeledUserHour": 0.04,
                            "sizing": {
                                "sku": "Standard_D4ads_v5",
                                "densityBasis": "prior",
                                "storageTier": {
                                    "tier": "filesPremiumV1Lrs",
                                    "feasible": True,
                                    "status": "priced",
                                    "monthlyCostUsd": 18.1,
                                    "floorDeltaUsd": 5.0,
                                },
                            },
                            "costModels": {
                                "computeMeterName": "windowsPaygHourly",
                                "ahubEligibleAttested": False,
                                "autoscaleDutyCyclePct": 34.25,
                                "models": {
                                    "payg": {"status": "priced", "effectiveHourlyUsd": 0.25, "commitmentHourlyUsd": 0.25, "monthlyUsd": 125.0, "annualUsd": 1500.0},
                                    "sp1y": {"status": "unavailable"},
                                    "sp3y": {"status": "unavailable"},
                                    "ri1y": {"status": "unavailable"},
                                    "ri3y": {"status": "unavailable"},
                                },
                            },
                        }
                    ],
                    "recommendation": {
                        "primaryCandidateId": "avd-pooled:Standard_D4ads_v5",
                        "primaryStatus": "priced",
                        "rationale": "Lowest recurring TCO.",
                        "runnerUpCandidateIds": [],
                        "runnerUpSimplicityCallouts": [
                            {
                                "candidateId": "win365-enterprise:4vcpu_16gb_128gb",
                                "target": "win365-enterprise",
                                "opsOverheadTier": "saas-managed",
                                "deltaMonthlyUsd": 22.0,
                                "pctDelta": 10.0,
                                "callout": "Simpler option is +$22.00/mo above primary.",
                            }
                        ],
                        "quoteRequiredAlternatives": [
                            {
                                "candidateId": "win365-flex-shared:4vcpu_16gb_128gb",
                                "target": "win365-flex-shared",
                                "status": "partial-quote-required",
                                "billingUnit": "$/user/mo",
                                "breakEvenPerUnitUsd": 49.1,
                                "guidance": "Wins vs. primary if quoted <= $49.10/user/mo",
                            }
                        ],
                    },
                    "handoff": {
                        "type": "deploy-config-seed",
                        "seedRef": "ab12cd34:avd-pooled:Standard_D4ads_v5",
                    },
                }
            ],
        }
        with self.assertRaises(OverrideEgressError):
            enforce_export_policy(full_plan, export_mode="public-redacted")
        full_stripped = strip_override_dollars(full_plan)
        enforce_export_policy(full_stripped, export_mode="public-redacted")
        self.assertEqual(full_stripped["cohorts"][0]["recommendation"]["runnerUpSimplicityCallouts"], [])
        self.assertNotIn("quoteRequiredAlternatives", full_stripped["cohorts"][0]["recommendation"])
        self.assertNotIn("costPerGoodUserHour", full_stripped["cohorts"][0]["candidates"][0])
        self.assertNotIn("costPerModeledUserHour", full_stripped["cohorts"][0]["candidates"][0])
        self.assertNotIn("monthlyCostUsd", full_stripped["cohorts"][0]["candidates"][0]["sizing"]["storageTier"])
        self.assertNotIn("floorDeltaUsd", full_stripped["cohorts"][0]["candidates"][0]["sizing"]["storageTier"])

        # Dollar amounts embedded in arbitrary prose (e.g., recommendation.rationale) must be rejected & scrubbed.
        prose_plan = copy.deepcopy(full_stripped)
        prose_plan["cohorts"][0]["recommendation"]["rationale"] = "Negotiated rate saves $123.45/mo vs list."
        prose_plan["cohorts"][0]["eliminatedTargets"] = [
            {
                "target": "win365-enterprise",
                "stage": "feasibility",
                "ruleId": "custom-note",
                "citationId": "local",
                "reason": "Alternative quoted at $85/user/mo.",
            }
        ]
        with self.assertRaises(OverrideEgressError):
            enforce_export_policy(prose_plan, export_mode="public-redacted")
        prose_stripped = strip_override_dollars(prose_plan)
        enforce_export_policy(prose_stripped, export_mode="public-redacted")
        self.assertNotIn("$123", prose_stripped["cohorts"][0]["recommendation"]["rationale"])
        self.assertNotIn("$85", prose_stripped["cohorts"][0]["eliminatedTargets"][0]["reason"])
        self.assertIn("[omitted-override-amount]", prose_stripped["cohorts"][0]["recommendation"]["rationale"])
        try:
            import jsonschema
        except ImportError:
            jsonschema = None
        if jsonschema is not None:
            schema = json.loads(
                (Path(__file__).resolve().parent.parent / "site" / "deploy" / "workload-plan.schema.json").read_text(encoding="utf-8")
            )
            jsonschema.Draft202012Validator(schema).validate(full_stripped)

        # Reject UUID / email / IPv4 in public-redacted plan.
        for bad_val in ("00000000-0000-0000-0000-000000000000", "user@contoso.com", "10.0.1.5"):
            with self.assertRaises(ValueError):
                enforce_export_policy({"customOverridesApplied": False, "note": bad_val})

    def test_codeql_clear_text_logging_guard_zero_billing_vars(self) -> None:
        engine_dir = Path(__file__).resolve().parent.parent / "scripts" / "sizing_cost_engine"
        finops_cli = Path(__file__).resolve().parent.parent / "scripts" / "finops" / "refresh_pricing_catalog.py"
        for py_path in [*sorted(engine_dir.glob("*.py")), finops_cli]:
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn_src = ast.unparse(node.func)
                if not any(tok in fn_src for tok in ("print", "stderr", "log", "warn", "error", "info", "debug")):
                    continue
                for arg in [*node.args, *(kw.value for kw in node.keywords)]:
                    bad = [
                        n.id
                        for n in ast.walk(arg)
                        if isinstance(n, ast.Name) and "billing" in n.id.lower()
                    ]
                    self.assertEqual(bad, [], f"{py_path.name}:{node.lineno} interpolates billing var: {bad}")


class TestPricingCatalogAndOverrides(unittest.TestCase):
    def test_catalog_hash_stale_and_clock_skew(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cat_path, lock_path = _write_catalog_and_lock(Path(tmp), _make_synthetic_catalog())

            # Exactly 30d passes.
            cat = verify_and_load_catalog(cat_path, lock_path, now_utc="2026-12-31T00:00:00Z")
            self.assertFalse(cat["_stalePriceSnapshot"])
            self.assertTrue(cat["_catalogSha256"].startswith("sha256:"))

            # 31d fails closed in strict mode, warns in non-strict mode.
            with self.assertRaises(StaleCatalogError):
                verify_and_load_catalog(cat_path, lock_path, now_utc="2027-01-01T00:00:00Z", strict_stale=True)
            stale_cat = verify_and_load_catalog(
                cat_path, lock_path, now_utc="2027-01-01T00:00:00Z", strict_stale=False
            )
            self.assertTrue(stale_cat["_stalePriceSnapshot"])

            # -1d clock skew fails closed immediately even with strict_stale=False.
            with self.assertRaises(CatalogIntegrityError):
                verify_and_load_catalog(
                    cat_path, lock_path, now_utc="2026-11-30T00:00:00Z", strict_stale=False
                )

            # Tampered byte rejected pre-parse.
            raw = cat_path.read_bytes()
            tampered = raw.replace(b'"1.0.0"', b'"1.0.1"')
            cat_path.write_bytes(tampered)
            with self.assertRaises(CatalogIntegrityError):
                verify_and_load_catalog(cat_path, lock_path, now_utc="2026-12-10T00:00:00Z")

    def test_resolve_meter_rejects_raw_zero(self) -> None:
        self.assertEqual(resolve_meter({"value": 0.41}), (0.41, None))
        self.assertEqual(resolve_meter({"status": "quote-required"}), (None, "quote-required"))
        for bad in (0, 0.0, False, {"value": -1}, {"value": True}, {"value": 1, "status": "unavailable"}):
            with self.assertRaises(PricingError):
                resolve_meter(bad)

    def test_overrides_path_confinement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Inside .git working tree -> rejected.
            repo_dir = root / "fakerepo"
            (repo_dir / ".git").mkdir(parents=True)
            ov_git = repo_dir / "overrides.json"
            ov_git.write_bytes(
                json.dumps({"schema": "avd-pricing-overrides/v1", "exportable": False}).encode("utf-8")
            )
            with self.assertRaises(OverridePathError):
                load_pricing_overrides(ov_git)

            # Inside OneDrive path -> rejected.
            od_dir = root / "OneDrive"
            od_dir.mkdir()
            ov_od = od_dir / "overrides.json"
            ov_od.write_bytes(
                json.dumps({"schema": "avd-pricing-overrides/v1", "exportable": False}).encode("utf-8")
            )
            with self.assertRaises(OverridePathError):
                load_pricing_overrides(ov_od)

            # Outside both -> accepted only when exportable=False.
            clean_dir = root / "local-secure"
            clean_dir.mkdir()
            ov_ok = clean_dir / "overrides.json"
            ov_ok.write_bytes(
                json.dumps({"schema": "avd-pricing-overrides/v1", "exportable": False}).encode("utf-8")
            )
            loaded = load_pricing_overrides(ov_ok)
            self.assertIs(loaded["exportable"], False)

            ov_bad = clean_dir / "bad.json"
            ov_bad.write_bytes(
                json.dumps({"schema": "avd-pricing-overrides/v1", "exportable": True}).encode("utf-8")
            )
            with self.assertRaises(PricingError):
                load_pricing_overrides(ov_bad)

    def test_cloud_mapping_and_interrogation_13_keys(self) -> None:
        self.assertEqual(
            map_cloud_environment("ussec")["sovereignNotice"],
            SOVEREIGN_VERIFY_NOTICE,
        )
        self.assertEqual(map_cloud_environment("gcch")["win365CloudTopology"], "gcch-native")
        self.assertEqual(map_cloud_environment("gcc", gcc_topology="gcc-gov")["pricingCloudKey"], "usgov")

        cat = _make_synthetic_catalog()
        snap = extract_interrogation_rate_snapshot(cat, "commercial:eastus2")
        expected_keys = {
            "vmRateMeterName",
            "d8adsV5HourlyUsd",
            "d4adsV5ProxyHourlyUsd",
            "p10OsDiskMonthlyUsd",
            "premiumFilesV1PerGibMonthlyUsd",
            "activeHoursPerMonth",
            "pooledSessionsPerHost",
            "pooledMinHosts",
            "pooledHeadroomRatio",
            "profileBaseGibPerUser",
            "profilePackingFactor",
            "filesV1MinGib",
            "filesV2SsdGibHourUsd",
            "filesV2SsdIopsHourUsd",
            "filesV2SsdThroughputMibpsHourUsd",
            "filesV2SsdMinGib",
            "filesV2SsdFreeIopsBase",
            "filesV2SsdFreeThroughputBaseMibps",
            "filesV2HddGibHourUsd",
            "filesV2HddIopsHourUsd",
            "filesV2HddThroughputMibpsHourUsd",
            "filesV2HddMinGib",
            "filesV2HddFreeIopsBase",
            "filesV2HddFreeThroughputBaseMibps",
            "storageBillableHoursPerMonth",
            "snapshotDate",
            "freshnessDays",
        }
        self.assertEqual(set(snap.keys()), expected_keys)
        self.assertEqual(snap["vmRateMeterName"], "windowsPaygHourly")
        self.assertEqual(snap["d8adsV5HourlyUsd"], 0.752)
        self.assertEqual(snap["profilePackingFactor"], 1.25)


class TestSizingAndUxGate(unittest.TestCase):
    def test_g4_nv36_bypasses_32_vcpu_cap_and_grid_25_per_vm(self) -> None:
        vms = _make_synthetic_catalog()["regions"]["commercial:eastus2"]["vms"]
        # CPU-only 48 vCPU eliminated.
        res_cpu48 = size_vm_sku(
            "Standard_D48as_v5",
            vms["Standard_D48as_v5"],
            user_count=100,
            peak_concurrent_users=80,
            cpu_p95_per_user=0.25,
            mem_p99_per_user=2.0,
        )
        self.assertFalse(res_cpu48["valid"])
        self.assertEqual(res_cpu48["eliminatedRuleId"], "cpu-multisession-32-vcpu-cap")

        # GPU 36 vCPU bypasses cap; VRAM allows 24/0.5 = 48, but GRID caps at 25/VM.
        res_nv36 = size_vm_sku(
            "Standard_NV36ads_A10_v5",
            vms["Standard_NV36ads_A10_v5"],
            user_count=60,
            peak_concurrent_users=50,
            cpu_p95_per_user=0.5,
            mem_p99_per_user=4.0,
            gpu_required=True,
            vram_per_user_gib=0.5,
        )
        self.assertTrue(res_nv36["valid"])
        self.assertEqual(res_nv36["maxSessions"], 25)
        self.assertEqual(res_nv36["boundBy"], "grid-entitlement")

    def test_g7_profile_packing_once_and_g1_storm_iops(self) -> None:
        # 100 * 10 * 1.25 = 1250 GiB (NOT 1562.5 / 1563).
        st = size_profile_storage(
            user_count=100,
            peak_concurrent_users=80,
            profile_p95_gib=10.0,
            steady_iops_p95=4.0,
            storm_iops_p95=200.0,
        )
        self.assertEqual(st["requiredGiB"], 1250)
        self.assertEqual(st["peakStormIops"], 16000)
        # Blended usage = 80 * (0.75 * 4 + 0.25 * 200) = 4240.0
        self.assertEqual(st["monthlyAvgIops"], 4240.0)

        # Tier selector binds to storm IOPS. Single-share (allow_sharding=False) rejects 40000 > 35000 (cached) and 15000 > 12000 (uncached).
        ps = _make_synthetic_catalog()["regions"]["commercial:eastus2"]["profileStorage"]
        sel = select_storage_tier(
            1250, 40000, 4240.0, ps, hours_per_month=730, smb_metadata_caching=True, allow_sharding=False
        )
        v2_ssd = next(t for t in sel["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        self.assertFalse(v2_ssd["feasible"])
        self.assertEqual(v2_ssd["status"], "iops-ceiling-exceeded")

        sel_uncached = select_storage_tier(
            1250, 15000, 4240.0, ps, hours_per_month=730, smb_metadata_caching=False, allow_sharding=False
        )
        v2_uncached = next(t for t in sel_uncached["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        self.assertFalse(v2_uncached["feasible"])
        self.assertEqual(v2_uncached["status"], "iops-ceiling-exceeded")

        # Multi-share sharding scales sharesRequired and Provisioned v2 bills peak provisioned IOPS * 730.
        sel_sharded = select_storage_tier(
            1250, 40000, 4240.0, ps, hours_per_month=730, smb_metadata_caching=True, allow_sharding=True
        )
        v2_sharded = next(t for t in sel_sharded["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        self.assertTrue(v2_sharded["feasible"])
        self.assertEqual(v2_sharded["sharesRequired"], 2)
        self.assertEqual(v2_sharded["maxIops"], 70000)
        # Verify monthly cost bills provisioned peak (40000) IOPS + throughput prior, not monthly_avg_iops (4240).
        sel_low_peak = select_storage_tier(
            1250, 4240, 4240.0, ps, hours_per_month=730, smb_metadata_caching=True, allow_sharding=True
        )
        v2_low_peak = next(t for t in sel_low_peak["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        self.assertGreater(v2_sharded["monthlyCostUsd"], v2_low_peak["monthlyCostUsd"])

        # ANF hourly rate * 730 -> 4 TiB Standard = $604.00/mo, never undercutting Files v1.
        sel_anf = select_storage_tier(100, 400, 100.0, ps, prefer_federal_anf_floor=True, hours_per_month=730)
        anf_tier = next(t for t in sel_anf["evaluatedTiers"] if t["tier"] == "anf:standard")
        self.assertEqual(anf_tier["monthlyCostUsd"], 604.00)
        self.assertNotEqual(sel_anf["selected"]["tier"], "anf:standard")

        # Files v1 multi-share scales billable_gib by shares_required * min_gib.
        sel_v1_shard = select_storage_tier(50, 160000, 5000.0, ps, hours_per_month=730)
        v1_tier = next(t for t in sel_v1_shard["evaluatedTiers"] if t["tier"] == "filesPremiumV1")
        self.assertEqual(v1_tier["sharesRequired"], 2)
        self.assertEqual(v1_tier["billableGiB"], 200)

    def test_files_v2_5x_guardrail_and_learn_baselines(self) -> None:
        from scripts.sizing_cost_engine.sizing import files_v2_guardrail_min_gib

        # Exact Microsoft Learn 5x recommended-value boundaries (SSD).
        self.assertEqual(files_v2_guardrail_min_gib("ssd", 15160, 100), 32)
        self.assertEqual(files_v2_guardrail_min_gib("ssd", 15161, 100), 33)
        self.assertEqual(files_v2_guardrail_min_gib("ssd", 3000, 520), 32)
        self.assertEqual(files_v2_guardrail_min_gib("ssd", 3000, 521), 41)

        # Exact Microsoft Learn 5x recommended-value boundaries (HDD).
        self.assertEqual(files_v2_guardrail_min_gib("hdd", 5035, 60), 32)
        self.assertEqual(files_v2_guardrail_min_gib("hdd", 5036, 60), 36)
        self.assertEqual(files_v2_guardrail_min_gib("hdd", 500, 305), 32)
        self.assertEqual(files_v2_guardrail_min_gib("hdd", 500, 306), 51)
        self.assertEqual(files_v2_guardrail_min_gib("hdd", 12288, 410), 7286)

        ps = _make_synthetic_catalog()["regions"]["commercial:eastus2"]["profileStorage"]

        # SSD guardrail raises billableGiB and exposes floorDeltaUsd when IOPS > 5x recommended
        # (with smb_metadata_caching=True so single-share ceiling is 35000 IOPS rather than uncached 12000).
        sel_ssd = select_storage_tier(
            32, 15161, 1000.0, ps, throughput_mibps=100, hours_per_month=730, smb_metadata_caching=True
        )
        ssd_tier = next(t for t in sel_ssd["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        self.assertEqual(ssd_tier["sharesRequired"], 1)
        self.assertEqual(ssd_tier["billableGiB"], 33)
        self.assertGreater(ssd_tier["floorDeltaUsd"], 0.0)

        # Uncached SSD metadata ceiling (12000 IOPS) shards 15161 IOPS into 2 shares (64 GiB floor).
        sel_ssd_uncached = select_storage_tier(
            32, 15161, 1000.0, ps, throughput_mibps=100, hours_per_month=730, smb_metadata_caching=False
        )
        ssd_uncached_tier = next(t for t in sel_ssd_uncached["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        self.assertEqual(ssd_uncached_tier["sharesRequired"], 2)
        self.assertEqual(ssd_uncached_tier["billableGiB"], 64)

        # HDD guardrail raises billableGiB to 6996 at the 12000 metadata IOPS ceiling and 51 for 306 MiB/s.
        sel_hdd_iops = select_storage_tier(4096, 12000, 1000.0, ps, throughput_mibps=410, hours_per_month=730)
        hdd_iops_tier = next(t for t in sel_hdd_iops["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Hdd")
        self.assertEqual(hdd_iops_tier["sharesRequired"], 1)
        self.assertEqual(hdd_iops_tier["billableGiB"], 6996)
        self.assertEqual(hdd_iops_tier["maxIops"], 12000)
        self.assertGreater(hdd_iops_tier["floorDeltaUsd"], 0.0)

        # M2: HDD 12,000 metadata IOPS ceiling shards 12288 IOPS into 2 shares and rejects when allow_sharding=False.
        sel_hdd_sharded = select_storage_tier(
            4096, 12288, 1000.0, ps, throughput_mibps=409.6, hours_per_month=730, allow_sharding=True
        )
        hdd_sharded = next(t for t in sel_hdd_sharded["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Hdd")
        self.assertTrue(hdd_sharded["feasible"])
        self.assertEqual(hdd_sharded["sharesRequired"], 2)
        self.assertEqual(hdd_sharded["maxIops"], 24000)
        self.assertEqual(hdd_sharded["billableGiB"], 4096)

        sel_hdd_noshard = select_storage_tier(
            4096, 12288, 1000.0, ps, throughput_mibps=409.6, hours_per_month=730, allow_sharding=False
        )
        hdd_noshard = next(t for t in sel_hdd_noshard["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Hdd")
        self.assertFalse(hdd_noshard["feasible"])
        self.assertEqual(hdd_noshard["status"], "iops-ceiling-exceeded")
        self.assertEqual(hdd_noshard["maxIops"], 12000)

        # M2: provisioned_tp aligns with ceiled tp_per_share (409.6 -> 410 MiB/s => $704.03 on centralus rates).
        from scripts.sizing_cost_engine.sizing import (
            FILES_V2_HDD_MAX_IOPS,
            _eval_files_v2,
        )

        ps_centralus_hdd = {
            "gibHourUsd": _m(0.000012),
            "iopsHourUsd": _m(0.000068),
            "throughputMibpsHourUsd": _m(0.000101),
            "minGiB": 32,
            "freeIopsBase": 0,
            "freeIopsPerGiB": 0,
            "freeThroughputBaseMibps": 0,
            "freeThroughputPerGiBMibps": 0,
        }
        ev_4096 = _eval_files_v2(
            "filesProvisionedV2Hdd",
            4096,
            12288,
            1000.0,
            ps_centralus_hdd,
            max_share_iops=FILES_V2_HDD_MAX_IOPS,
            max_throughput_mibps=5120,
            throughput_mibps=409.6,
            hours_per_month=730,
        )
        self.assertEqual(ev_4096["billableGiB"], 7286)
        self.assertEqual(ev_4096["monthlyCostUsd"], 704.03)

        sel_hdd_tp = select_storage_tier(32, 500, 100.0, ps, throughput_mibps=306, hours_per_month=730)
        hdd_tp_tier = next(t for t in sel_hdd_tp["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Hdd")
        self.assertEqual(hdd_tp_tier["billableGiB"], 51)

        # HDD zero free baseline + 500 IOPS / 60 MiB/s minimum provisionable billing floor.
        sel_hdd_floor = select_storage_tier(100, 300, 100.0, ps, throughput_mibps=10, hours_per_month=730)
        hdd_floor_tier = next(t for t in sel_hdd_floor["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Hdd")
        expected_hdd = round_usd((100 * 0.00005 + 500 * 0.00001 + 60 * 0.00004) * 730)
        self.assertEqual(hdd_floor_tier["monthlyCostUsd"], expected_hdd)

        # SSD flat free baseline (3000 IOPS / 100 MiB/s, zero per-GiB deduction): 1024 GiB, 4000 IOPS bills 1000 IOPS.
        sel_ssd_flat = select_storage_tier(1024, 4000, 500.0, ps, throughput_mibps=100, hours_per_month=730)
        ssd_flat_tier = next(t for t in sel_ssd_flat["evaluatedTiers"] if t["tier"] == "filesProvisionedV2Ssd")
        expected_ssd = round_usd((1024 * 0.0002 + 1000 * 0.00002) * 730)
        self.assertEqual(ssd_flat_tier["monthlyCostUsd"], expected_ssd)

    def test_os_disk_never_ephemeral_in_usgov(self) -> None:
        vm = _make_synthetic_catalog()["regions"]["commercial:eastus2"]["vms"]["Standard_D8ads_v5"]
        comm_eph = select_os_disk(vm, "commercial", is_pooled=True, session_host_config_enabled=True)
        self.assertEqual(comm_eph["diskType"], "ephemeral")
        gov_mng = select_os_disk(vm, "gcch", is_pooled=True, session_host_config_enabled=True)
        self.assertEqual(gov_mng["diskType"], "managed")

    def test_quota_aggregator(self) -> None:
        agg = aggregate_regional_quota(
            [
                {"subscription": "sub1", "region": "eastus2", "quotaFamily": "standardDADSv5Family", "vcpu": 32},
                {"subscription": "sub1", "region": "eastus2", "quotaFamily": "standardDADSv5Family", "vcpu": 64},
            ],
            quota_limits={("sub1", "eastus2", "standardDADSv5Family"): {"used": 10, "limit": 100}},
        )
        self.assertEqual(agg["regionalCapacityStatus"], "quota-exceeded")

    def test_c1_ux_gate_blocks_logon_hot_and_aggregate_ram(self) -> None:
        gate_logon = evaluate_ux_gate(
            logon_duration_p95_seconds=58.0,
            observed_host_cpu_p95_pct=22.0,
        )
        self.assertTrue(gate_logon["uxGateBlocked"])
        self.assertIn("logon-hot", gate_logon["uxBlockReasons"])
        self.assertEqual(gate_logon["downsizeStatus"], "deferred-pending-ux-fix")
        self.assertTrue(len(gate_logon["remediationActions"]) > 0)

        # Low per-user p99 (2 GiB) * high session count (14) saturates (32 - 3 = 29 GiB) -> 96.55%.
        gate_ram = evaluate_ux_gate(
            projected_sessions_per_host=14,
            mem_p99_gib_per_user=2.0,
            host_memory_gib=32.0,
            os_overhead_gib=3.0,
            peak_storm_iops=90000,
            target_storage_max_iops=100000,
            measurement_gate_passed=False,
        )
        self.assertTrue(gate_ram["uxGateBlocked"])
        self.assertIn("memory-tight", gate_ram["uxBlockReasons"])
        self.assertIn("storage-storm-clip", gate_ram["uxBlockReasons"])
        self.assertIn("insufficient-telemetry", gate_ram["uxBlockReasons"])
        self.assertGreater(gate_ram["projectedRamUtilPct"], 95.0)


class TestAutoscaleAndTco(unittest.TestCase):
    def test_weekend_730_calendar_and_invalid_31_days(self) -> None:
        sched = simulate_autoscale_schedule(
            100,
            10,
            12,
            business_days=22,
            min_active_hosts=1,
            min_active_hosts_offhours=2,
            ramp_up_lead_hour=True,
        )
        self.assertEqual(sched["offHoursMonth"], 202)
        self.assertEqual(sched["totalHostHours"], 12 * 730)
        self.assertAlmostEqual(
            sched["activeHostHours"] + sched["deallocatedHostHours"],
            sched["totalHostHours"],
            places=2,
        )

        with self.assertRaises(ValueError):
            simulate_autoscale_schedule(100, 10, 12, business_days=31)

    def test_five_models_non_ahub_ri_trap_and_partial_commitment(self) -> None:
        vm = _make_synthetic_catalog()["regions"]["commercial:eastus2"]["vms"]["Standard_D8ads_v5"]
        res = compute_five_models(
            vm,
            total_hosts=10,
            active_host_hours=1800.0,
            ahub_eligible_attested=False,
            min_active_hosts=2,
        )
        self.assertEqual(res["computeMeterName"], "windowsPaygHourly")
        # 1800 / 7300 = 24.66% duty cycle -> RI 1Y break-even (~62.5%) triggers RI trap.
        self.assertTrue(res["models"]["ri1y"]["riTrapDetected"])
        self.assertIsNotNone(res["models"]["ri1y"]["partialMinActiveCommitmentMonthlyUsd"])
        self.assertEqual(res["models"]["payg"]["monthlyUsd"], round_usd(1800.0 * 0.752))

        # US Gov SP unavailable (never $0).
        gov_vm = _make_synthetic_catalog()["regions"]["usgov:usgovvirginia"]["vms"]["Standard_D8ads_v5"]
        gov_res = compute_five_models(gov_vm, total_hosts=4, active_host_hours=720.0)
        self.assertEqual(gov_res["models"]["sp1y"]["status"], "unavailable")
        self.assertIsNone(gov_res["models"]["sp1y"]["monthlyUsd"])

    def test_h4_exact_decimal_ri_trap_boundaries_and_invalid_term(self) -> None:
        from scripts.sizing_cost_engine.pricing import ri_hourly_from_total
        from scripts.sizing_cost_engine.tco import _ri_hourly_dec_from_total

        # Standard_D8as_v6 ri3y: exact 33.661878...% -> rounded 33.66%.
        # At duty = 33.660939%, exact Decimal must detect RI trap (True), avoiding false negative.
        d8as_v6 = {
            "ahbHourly": _m(0.41),
            "windowsPaygHourly": _m(0.778),
            "sp1yHourly": _m(0.24928),
            "sp3yHourly": _m(0.16605),
            "ri1yTotal": _m(1877.0, "perTermUpfront", "upfront-total"),
            "ri3yTotal": _m(3627.0, "perTermUpfront", "upfront-total"),
        }
        res_d8 = compute_five_models(
            d8as_v6, total_hosts=10, active_host_hours=7300 * 0.33660939, ahub_eligible_attested=True
        )
        self.assertEqual(res_d8["models"]["ri3y"]["breakEvenUtilizationPct"], 33.66)
        self.assertIs(res_d8["models"]["ri3y"]["riTrapDetected"], True)

        # Standard_D2as_v6 ri1y: exact 51.979430...% -> rounded 51.98%.
        # At duty = 51.979715%, exact Decimal must NOT trigger RI trap (False), avoiding false positive.
        d2as_v6 = {
            "ahbHourly": _m(0.103),
            "windowsPaygHourly": _m(0.195),
            "sp1yHourly": _m(0.062624),
            "sp3yHourly": _m(0.041715),
            "ri1yTotal": _m(469.0, "perTermUpfront", "upfront-total"),
            "ri3yTotal": _m(907.0, "perTermUpfront", "upfront-total"),
        }
        res_d2 = compute_five_models(
            d2as_v6, total_hosts=10, active_host_hours=7300 * 0.51979715, ahub_eligible_attested=True
        )
        self.assertEqual(res_d2["models"]["ri1y"]["breakEvenUtilizationPct"], 51.98)
        self.assertIs(res_d2["models"]["ri1y"]["riTrapDetected"], False)

        # Invalid ri_years (including bool True/False since bool subclasses int) raises PricingError.
        for bad_term in (0, 2, 5, True, False):
            with self.assertRaises(PricingError):
                _ri_hourly_dec_from_total(1000.0, bad_term)
            with self.assertRaises(PricingError):
                ri_hourly_from_total(1000.0, bad_term)

    def test_all_7_for_presets_and_reused_workspace_grant(self) -> None:
        comm = _make_synthetic_catalog()["regions"]["commercial:eastus2"]
        for preset in FOR_PRESETS:
            out = compute_for_standing_landing_zone(
                preset, comm, total_estate_hosts=10, is_reused_workspace=False
            )
            self.assertEqual(out["status"], "priced", f"Preset failed: {preset}")
            self.assertEqual(out["scope"], "landing-zone-estate")

        # 5 GB/mo free grant applied once on new workspace, 0 on reused.
        new_ws = compute_for_standing_landing_zone(
            "ent_std_q4_e5", comm, total_estate_hosts=10, is_reused_workspace=False
        )
        reused_ws = compute_for_standing_landing_zone(
            "ent_std_q4_e5", comm, total_estate_hosts=10, is_reused_workspace=True
        )
        self.assertEqual(new_ws["billableLogGb"], 5)
        self.assertEqual(reused_ws["billableLogGb"], 10)
        self.assertGreater(reused_ws["monthlyUsd"], new_ws["monthlyUsd"])

        # US Gov missing bastion/LA fails closed.
        gov = _make_synthetic_catalog()["regions"]["usgov:usgovvirginia"]
        gov_for = compute_for_standing_landing_zone("ent_std_q4_e5", gov, total_estate_hosts=10)
        self.assertEqual(gov_for["status"], "unavailable")
        self.assertIsNone(gov_for["monthlyUsd"])
        self.assertIn("bastionStandardHourly", gov_for["missingMeters"])
        self.assertIn("logAnalyticsIngestionPerGb", gov_for["missingMeters"])

    def test_layer_d_and_unit_hour_metric(self) -> None:
        ld = compute_layer_d(
            user_count=10,
            external_user_access_tier="desktopsAndApps",
            dual_run_one_time_usd=5000.0,
            physical_pc_baseline={
                "deviceCostUsd": 1400.0,
                "accessoriesUsd": 200.0,
                "refreshMonths": 48,
                "supportMonthlyUsd": 18.0,
            },
        )
        self.assertEqual(ld["externalUserAccess"], 100.0)
        self.assertIn("separate subscription", ld["externalUserAccessWarning"])
        self.assertEqual(ld["dualRunOneTime"], 5000.0)

        u_prior = compute_cost_per_user_hour(1000.0, 100, 160.0, is_ux_validated=False)
        self.assertEqual(u_prior["metricName"], "costPerModeledUserHour")
        u_good = compute_cost_per_user_hour(1000.0, 100, 160.0, is_ux_validated=True)
        self.assertEqual(u_good["metricName"], "costPerGoodUserHour")
        u_bad = compute_cost_per_user_hour(1000.0, 0, 160.0)
        self.assertIsNone(u_bad["value"])


class TestPlacementAndHandoffs(unittest.TestCase):
    def test_valid_targets_and_rule_ids_count(self) -> None:
        self.assertEqual(len(VALID_TARGETS), 10)
        self.assertNotIn("dev-box", VALID_TARGETS)
        self.assertNotIn("avd-classic", VALID_TARGETS)
        self.assertEqual(len(CANONICAL_RULE_IDS), 17)
        self.assertIn("avd-remoteapp-full-desktop", CANONICAL_RULE_IDS)
        self.assertIn("win365-reserve-contingency-only", CANONICAL_RULE_IDS)

        # Every ruleId emitted by stage1_eliminate_targets must be in CANONICAL_RULE_IDS.
        emitted_ids: set[str] = set()
        for cohort, env in (
            (
                {
                    "requestedTargets": ["dev-box", "avd-classic"],
                    "needsLocalAdmin": True,
                    "strict1to1Isolation": True,
                    "fullDesktopRequired": True,
                    "gpuRequired": True,
                    "connectivity": "disconnected",
                },
                "gcch",
            ),
            ({"multiSessionRequired": True, "osFamily": "client"}, "commercial"),
            ({"identityLane": "entra-ds"}, "commercial"),
            ({"gatewayPrivateLinkRequired": True}, "commercial"),
            ({}, "commercial"),  # win365-reserve-contingency-only
            ({"osFamily": "server", "identityLane": "entra-id", "azureLocalBuild": "23H2"}, "commercial"),
        ):
            _, elim = stage1_eliminate_targets(cohort, cloud_env=env)
            emitted_ids.update(e["ruleId"] for e in elim)
        self.assertEqual(len(emitted_ids), 15)
        self.assertTrue(emitted_ids.issubset(set(CANONICAL_RULE_IDS)))

    def test_stage3_tie_key_respects_ux_isolation_and_sovereign_ranks(self) -> None:
        # Synthetic equal-(TCO, opsOverheadTier) candidates where alphabetical target order
        # ("avd-a-pooled" < "avd-personal") previously picked a Pareto-dominated candidate.
        c_dom = {
            "candidateId": "avd-a-pooled:d8",
            "target": "avd-a-pooled",
            "status": "priced",
            "opsOverheadTier": "azure-iaas-managed",
            "uxIsolationFitRank": 0,
            "sovereignFitRank": 1,
            "recurringMonthlyTco": 100.0,
            "sizing": {"sku": "d8", "densityBasis": "prior"},
        }
        c_iso = {
            "candidateId": "avd-personal:d8",
            "target": "avd-personal",
            "status": "priced",
            "opsOverheadTier": "azure-iaas-managed",
            "uxIsolationFitRank": 1,
            "sovereignFitRank": 1,
            "recurringMonthlyTco": 100.0,
            "sizing": {"sku": "d8", "densityBasis": "prior"},
        }
        rec_iso = select_stage3_pareto_and_recommendation([c_dom, c_iso], user_count=10)
        self.assertEqual(rec_iso["primaryCandidateId"], "avd-personal:d8")
        self.assertTrue(c_iso["isParetoOptimal"])
        self.assertFalse(c_dom["isParetoOptimal"])

        # Sovereign tie-break when TCO, opsOverheadTier, and uxIsolationFitRank are equal.
        c_sov_low = {
            "candidateId": "avd-a-local:d8",
            "target": "avd-a-local",
            "status": "priced",
            "opsOverheadTier": "azure-iaas-managed",
            "uxIsolationFitRank": 1,
            "sovereignFitRank": 1,
            "recurringMonthlyTco": 100.0,
            "sizing": {"sku": "d8", "densityBasis": "prior"},
        }
        c_sov_high = {
            "candidateId": "avd-z-gov:d8",
            "target": "avd-z-gov",
            "status": "priced",
            "opsOverheadTier": "azure-iaas-managed",
            "uxIsolationFitRank": 1,
            "sovereignFitRank": 2,
            "recurringMonthlyTco": 100.0,
            "sizing": {"sku": "d8", "densityBasis": "prior"},
        }
        rec_sov = select_stage3_pareto_and_recommendation([c_sov_low, c_sov_high], user_count=10)
        self.assertEqual(rec_sov["primaryCandidateId"], "avd-z-gov:d8")
        self.assertTrue(c_sov_high["isParetoOptimal"])
        self.assertFalse(c_sov_low["isParetoOptimal"])

    def test_g5_azure_local_and_hybrid_and_sovereign(self) -> None:
        # Azure Local 23H2 + out-of-N-6 eliminated; avd-hybrid blocks client multi-session.
        feasible, elim = stage1_eliminate_targets(
            {
                "azureLocalBuild": "23H2",
                "osFamily": "client",
                "multiSessionRequired": True,
                "requestedTargets": ["dev-box", "avd-classic"],
            },
            cloud_env="commercial",
        )
        rule_ids = {e["ruleId"] for e in elim}
        self.assertIn("azure-local-eos-23h2-or-outside-n6", rule_ids)
        self.assertIn("avd-hybrid-no-client-multisession", rule_ids)
        self.assertIn("devbox-retiring-excluded", rule_ids)
        self.assertIn("avd-classic-retired-excluded", rule_ids)
        self.assertNotIn("azure-local", feasible)
        self.assertNotIn("avd-hybrid", feasible)

        # Out-of-window build 2601 eliminated.
        _, elim_n6 = stage1_eliminate_targets({"azureLocalBuild": "2601"}, cloud_env="commercial")
        self.assertIn("azure-local-eos-23h2-or-outside-n6", {e["ruleId"] for e in elim_n6})

        # Entra-only Server eliminates avd-hybrid.
        _, elim_srv = stage1_eliminate_targets(
            {"osFamily": "server", "identityLane": "entra-id"}, cloud_env="commercial"
        )
        self.assertIn("avd-hybrid-no-entra-only-server", {e["ruleId"] for e in elim_srv})

        # GCCH eliminates flex-shared and W365 GPU; USSEC emits sovereign notice.
        _, elim_ussec = stage1_eliminate_targets({"gpuRequired": True}, cloud_env="ussec")
        self.assertIn("win365-flex-shared-global-only", {e["ruleId"] for e in elim_ussec})
        self.assertIn("win365-gov-gpu-unavailable", {e["ruleId"] for e in elim_ussec})
        self.assertTrue(any(SOVEREIGN_VERIFY_NOTICE in e["reason"] for e in elim_ussec))

    def test_zero_priced_fallback_and_simplicity_callout(self) -> None:
        # All quote-required -> primaryCandidateId None.
        rec_none = select_stage3_pareto_and_recommendation(
            [
                {
                    "candidateId": "win365-enterprise:4vcpu",
                    "target": "win365-enterprise",
                    "status": "partial-quote-required",
                    "opsOverheadTier": "saas-managed",
                    "recurringMonthlyTco": None,
                },
                {
                    "candidateId": "azure-local:byo",
                    "target": "azure-local",
                    "status": "partial-quote-required",
                    "opsOverheadTier": "customer-hci-hybrid",
                    "recurringMonthlyTco": None,
                },
            ],
            user_count=20,
        )
        self.assertIsNone(rec_none["primaryCandidateId"])
        self.assertEqual(rec_none["primaryStatus"], "quote-required-only")
        units = {a["billingUnit"] for a in rec_none["quoteRequiredAlternatives"]}
        self.assertIn("$/user/mo", units)
        self.assertIn("$/physical-core/mo + $/active-vCPU/mo", units)

        # Simplicity callout within <= 15%.
        rec_simp = select_stage3_pareto_and_recommendation(
            [
                {
                    "candidateId": "avd-pooled:d8",
                    "target": "avd-pooled",
                    "status": "priced",
                    "opsOverheadTier": "azure-iaas-managed",
                    "uxIsolationFitRank": 2,
                    "sovereignFitRank": 1,
                    "recurringMonthlyTco": 1000.0,
                    "sizing": {"sku": "d8", "densityBasis": "prior"},
                },
                {
                    "candidateId": "win365-enterprise:4vcpu",
                    "target": "win365-enterprise",
                    "status": "priced",
                    "opsOverheadTier": "saas-managed",
                    "uxIsolationFitRank": 2,
                    "sovereignFitRank": 1,
                    "recurringMonthlyTco": 1120.0,
                    "sizing": {"sku": "4vcpu", "densityBasis": "prior"},
                },
            ],
            simplicity_threshold=0.15,
        )
        self.assertEqual(rec_simp["primaryCandidateId"], "avd-pooled:d8")
        self.assertEqual(len(rec_simp["runnerUpSimplicityCallouts"]), 1)

        # $0 primary uses absolute-dollar delta (no ZeroDivisionError).
        rec_zero = select_stage3_pareto_and_recommendation(
            [
                {
                    "candidateId": "avd-pooled:d8",
                    "target": "avd-pooled",
                    "status": "priced",
                    "opsOverheadTier": "azure-iaas-managed",
                    "uxIsolationFitRank": 2,
                    "sovereignFitRank": 1,
                    "recurringMonthlyTco": 0.0,
                    "sizing": {"sku": "d8", "densityBasis": "prior"},
                },
                {
                    "candidateId": "win365-enterprise:4vcpu",
                    "target": "win365-enterprise",
                    "status": "priced",
                    "opsOverheadTier": "saas-managed",
                    "uxIsolationFitRank": 2,
                    "sovereignFitRank": 1,
                    "recurringMonthlyTco": 45.0,
                    "sizing": {"sku": "4vcpu", "densityBasis": "prior"},
                },
            ]
        )
        self.assertIsNone(rec_zero["runnerUpSimplicityCallouts"][0]["pctDelta"])
        self.assertIn("+$45.00/mo", rec_zero["runnerUpSimplicityCallouts"][0]["callout"])

    def test_win365_and_byo_handoffs(self) -> None:
        self.assertEqual(calculate_win365_license_count("enterprise", user_count=20), (20, "dedicated-1-to-1"))
        self.assertEqual(calculate_win365_license_count("flex-shared", user_count=20), (20, "shared-non-persistent-1-to-1"))
        self.assertEqual(
            calculate_win365_license_count("flex-dedicated", user_count=90, peak_concurrent_users=25),
            (30, "dedicated-3-to-1"),
        )
        self.assertEqual(
            calculate_win365_license_count("reserve", physical_pc_fleet=200, expected_concurrent_failure_pct=0.05),
            (10, "reserve-contingency"),
        )

        ho = build_win365_handoff(
            "flex-dedicated",
            "4vcpu_16gb_128gb",
            user_count=90,
            peak_concurrent_users=25,
            cloud_env="gcc",
            gcc_topology="gcc-gov",
            network_mode="anc",
        )
        self.assertEqual(ho["schema"], "win365-handoff/v1")
        self.assertEqual(ho["licenseCount"], 30)
        self.assertIn("policyStarter", ho)
        for url in ho["guidanceLinks"]:
            self.assertTrue(url.startswith("https://learn.microsoft.com/"))
            self.assertFalse(url.endswith(".exe"))

        byo = build_byo_deployer_handoff("abc12345", "azure-local", {}, "commercial")
        self.assertEqual(byo["schema"], "byo-deployer-handoff/v1")
        self.assertTrue(any("DoNotDelete" in dep for dep in byo["teardownDependencies"]))

    def test_win365_flex_shared_c26_fail_closed_gate(self) -> None:
        # Commercial allows win365-flex-shared via vendored C26.
        feasible_comm, elim_comm = stage1_eliminate_targets({}, cloud_env="commercial")
        self.assertIn("win365-flex-shared", feasible_comm)
        self.assertNotIn("win365-flex-shared-global-only", {e["ruleId"] for e in elim_comm})

        # Non-commercial clouds eliminate win365-flex-shared and fail closed.
        for env in ("gcc", "gcch", "dod", "ussec", "usnat"):
            feasible, elim = stage1_eliminate_targets({}, cloud_env=env)
            self.assertNotIn("win365-flex-shared", feasible, env)
            self.assertIn("win365-flex-shared-global-only", {e["ruleId"] for e in elim}, env)

        # False, "unknown", or missing C26 capability fails closed even in commercial.
        for caps in (
            {"win365FrontlineShared": False},
            {"win365FrontlineShared": "unknown"},
            {},
        ):
            feasible_c, elim_c = stage1_eliminate_targets(
                {}, cloud_env="commercial", cloud_capabilities=caps
            )
            self.assertNotIn("win365-flex-shared", feasible_c)
            self.assertIn("win365-flex-shared-global-only", {e["ruleId"] for e in elim_c})

        # Candidate builder and handoff fail closed on gcch and non-True capability values.
        for kwargs in (
            {"cloud_env": "gcch", "gcc_topology": "gcc-fedramp"},
            {"cloud_env": "commercial", "cloud_capabilities": {"win365FrontlineShared": False}},
            {"cloud_env": "commercial", "cloud_capabilities": {"win365FrontlineShared": "unknown"}},
        ):
            with self.assertRaises(ValueError):
                _build_win365_candidate(
                    "win365-flex-shared",
                    {"userCount": 20},
                    {},
                    cloud_env=kwargs["cloud_env"],
                    gcc_topology=kwargs.get("gcc_topology", "gcc-fedramp"),
                    cloud_capabilities=kwargs.get("cloud_capabilities"),
                )
            with self.assertRaises(ValueError):
                build_win365_handoff("flex-shared", "4vcpu_16gb_128gb", user_count=20, **kwargs)

        # Dedicated mode remains allowed in gcch.
        ho_ded = build_win365_handoff(
            "flex-dedicated",
            "4vcpu_16gb_128gb",
            user_count=30,
            cloud_env="gcch",
            network_mode="anc",
        )
        self.assertEqual(ho_ded["edition"], "flex-dedicated")


class TestEndToEndAndCli(unittest.TestCase):
    def test_build_workload_plan_and_cli_exit_codes(self) -> None:
        cat = _make_synthetic_catalog()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat_path, lock_path = _write_catalog_and_lock(root, cat)
            intake = {
                "cloudEnvironment": "commercial",
                "region": "eastus2",
                "inputConfidence": "observed",
                "designPhilosophy": {"forStandingPreset": "ent_std_q4_e5"},
                "cohorts": [
                    {
                        "rawId": "kw-main",
                        "personaId": "knowledge-worker",
                        "userCount": 40,
                        "peakConcurrentUsers": 32,
                        "cpuP95PerUser": 0.25,
                        "memP99PerUser": 2.0,
                        "profileP95GiB": 10.0,
                        "steadyIopsP95": 4.0,
                        "stormIopsP95": 60.0,
                    },
                    {
                        "rawId": "eng-main",
                        "personaId": "developer",
                        "userCount": 20,
                        "peakConcurrentUsers": 16,
                        "cpuP95PerUser": 0.5,
                        "memP99PerUser": 3.0,
                        "needsLocalAdmin": True,
                    },
                    {
                        "rawId": "tiny-team",
                        "personaId": "task-worker",
                        "userCount": 6,
                    },
                ],
            }
            intake_path = root / "intake.json"
            intake_path.write_bytes((json.dumps(intake) + "\n").encode("utf-8"))
            out_path = root / "plan.json"

            # Direct Python call.
            loaded_cat = verify_and_load_catalog(cat_path, lock_path, now_utc="2026-12-15T00:00:00Z")
            plan = build_workload_plan(
                intake,
                loaded_cat,
                salt_bytes=b"0123456789abcdef",
                export_mode="public-redacted",
            )
            self.assertEqual(plan["schema"], "avd-workload-plan/v1")
            self.assertTrue(plan["hasSuppressedSmallCohorts"])
            self.assertEqual(len(plan["cohorts"]), 2)
            self.assertTrue(plan["planFingerprint"].startswith("sha256:"))

            # CLI success -> exit 0.
            rc_ok = cli_main(
                [
                    "--intake", str(intake_path),
                    "--catalog", str(cat_path),
                    "--lock", str(lock_path),
                    "--now-utc", "2026-12-15T00:00:00Z",
                    "--export-mode", "public-redacted",
                    "--out", str(out_path),
                ]
            )
            self.assertEqual(rc_ok, 0)
            self.assertTrue(out_path.exists())
            self.assertNotIn(b"\r", out_path.read_bytes())

            # CLI stale catalog -> exit 1.
            rc_stale = cli_main(
                [
                    "--intake", str(intake_path),
                    "--catalog", str(cat_path),
                    "--lock", str(lock_path),
                    "--now-utc", "2027-02-01T00:00:00Z",
                    "--out", str(out_path),
                ]
            )
            self.assertEqual(rc_stale, 1)

            # CLI clock skew -> exit 1.
            rc_skew = cli_main(
                [
                    "--intake", str(intake_path),
                    "--catalog", str(cat_path),
                    "--lock", str(lock_path),
                    "--now-utc", "2026-11-01T00:00:00Z",
                    "--out", str(out_path),
                ]
            )
            self.assertEqual(rc_skew, 1)

            # CLI override in public-redacted strips exact dollars and marks exportable=False.
            ov_path = root / "ov.json"
            ov_path.write_bytes(
                json.dumps({"schema": "avd-pricing-overrides/v1", "exportable": False}).encode("utf-8")
            )
            # Clear OneDrive env vars for isolated temp path check.
            with mock.patch.dict(os.environ, {}, clear=False):
                for k in ("OneDrive", "OneDriveCommercial", "OneDriveConsumer"):
                    os.environ.pop(k, None)
                rc_ov = cli_main(
                    [
                        "--intake", str(intake_path),
                        "--catalog", str(cat_path),
                        "--lock", str(lock_path),
                        "--overrides", str(ov_path),
                        "--now-utc", "2026-12-15T00:00:00Z",
                        "--export-mode", "public-redacted",
                        "--out", str(out_path),
                    ]
                )
            self.assertEqual(rc_ov, 0)
            ov_plan = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertIs(ov_plan["exportable"], False)
            self.assertEqual(ov_plan["pricingBasis"], "local-override")
            self.assertNotIn("estateSummary", ov_plan)

    def test_repo_catalog_integration_and_interrogation_rate_snapshot(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        cat_path = repo_root / "data" / "pricing" / "retail-catalog.snapshot.json"
        lock_path = repo_root / "data" / "pricing" / "retail-catalog.lock.json"
        self.assertTrue(cat_path.exists())
        self.assertTrue(lock_path.exists())

        catalog = verify_and_load_catalog(cat_path, lock_path, strict_stale=False)
        # Verify repo catalog freshness boundaries (pricedAtUtc == 2026-12-28T00:00:00Z): 30d pass, 31d fail, -1d fail.
        fresh_30d = verify_and_load_catalog(cat_path, lock_path, now_utc="2027-01-27T00:00:00Z", strict_stale=True)
        self.assertFalse(fresh_30d["_stalePriceSnapshot"])
        with self.assertRaises(StaleCatalogError):
            verify_and_load_catalog(cat_path, lock_path, now_utc="2027-01-28T00:00:00Z", strict_stale=True)
        with self.assertRaises(CatalogIntegrityError):
            verify_and_load_catalog(cat_path, lock_path, now_utc="2026-12-27T00:00:00Z", strict_stale=False)

        # Verify Learn-aligned NVads_A10_v5 specs across all 6 VM-bearing regions.
        for rk in (
            "commercial:centralus",
            "commercial:eastus2",
            "commercial:eastus",
            "usgov:usgovvirginia",
            "usgov:usgovarizona",
            "usgov:usgovtexas",
        ):
            vms = catalog["regions"][rk]["vms"]
            self.assertEqual(vms["Standard_NV12ads_A10_v5"]["tempDiskGiB"], 360, rk)
            self.assertEqual(vms["Standard_NV12ads_A10_v5"]["gpuVramGiB"], 8, rk)
            self.assertEqual(vms["Standard_NV36ads_A10_v5"]["tempDiskGiB"], 1440, rk)
        snap = extract_interrogation_rate_snapshot(catalog)
        expected_keys = (
            "snapshotId",
            "snapshotDate",
            "region",
            "catalogRegionKey",
            "currency",
            "d8adsV5HourlyUsd",
            "d4adsV5ProxyHourlyUsd",
            "p10OsDiskMonthlyUsd",
            "premiumFilesV1PerGibMonthlyUsd",
            "activeHoursPerMonth",
            "pooledSessionsPerHost",
            "pooledMinHosts",
            "pooledHeadroomRatio",
            "profileBaseGibPerUser",
            "profilePackingFactor",
            "filesV1MinGib",
            "freshnessDays",
            "missingOrStaleRatePolicy",
        )
        for key in expected_keys:
            self.assertIn(key, snap, f"Missing key {key}")
            self.assertIsNotNone(snap[key], f"Unexpected None for key {key}")
        self.assertEqual(snap["snapshotId"], "centralus-2026-12-22")
        self.assertEqual(snap["snapshotDate"], "2026-12-22")
        self.assertEqual(snap["vmRateMeterName"], "windowsPaygHourly")
        # centralus now carries live-verified non-AHUB Windows PAYG rates for D8ads_v5/D4ads_v5.
        self.assertEqual(snap["d8adsV5HourlyUsd"], 0.834)
        self.assertEqual(snap["d4adsV5ProxyHourlyUsd"], 0.417)
        # Regions missing windowsPaygHourly still fail closed to None (never AHUB fallback).
        snap_missing = extract_interrogation_rate_snapshot(catalog, region_key="commercial:eastus")
        self.assertEqual(snap_missing["vmRateMeterName"], "windowsPaygHourly")
        self.assertIsNone(snap_missing["d8adsV5HourlyUsd"])
        self.assertIsNone(snap_missing["d4adsV5ProxyHourlyUsd"])
        snap_ahub = extract_interrogation_rate_snapshot(catalog, ahub_eligible_attested=True)
        self.assertEqual(snap_ahub["vmRateMeterName"], "ahbHourly")
        self.assertEqual(snap_ahub["d8adsV5HourlyUsd"], 0.466)
        self.assertEqual(snap_ahub["d4adsV5ProxyHourlyUsd"], 0.233)
        self.assertEqual(snap["p10OsDiskMonthlyUsd"], 19.71)
        self.assertEqual(snap["premiumFilesV1PerGibMonthlyUsd"], 0.181)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            intake_path = root / "intake.json"
            out_path = root / "plan.json"
            intake_path.write_text(
                json.dumps(
                    {
                        "cloudEnvironment": "commercial",
                        "region": "centralus",
                        "cohorts": [
                            {
                                "rawCohortKey": "ops-centralus",
                                "personaId": "knowledge-worker",
                                "userCount": 40,
                                "peakConcurrentUsers": 32,
                                "cpuP95PerUser": 0.25,
                                "memP99PerUserGiB": 3.0,
                                "profileP95GiB": 25.0,
                                "steadyIopsP95": 4.0,
                                "stormIopsP95": 50.0,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rc = cli_main(
                [
                    "--intake", str(intake_path),
                    "--catalog", str(cat_path),
                    "--lock", str(lock_path),
                    "--now-utc", "2026-12-28T12:00:00Z",
                    "--export-mode", "public-redacted",
                    "--out", str(out_path),
                ]
            )
            self.assertEqual(rc, 0)
            plan = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(plan["schema"], "avd-workload-plan/v1")
            self.assertTrue(plan["exportable"])
            self.assertRegex(plan["planFingerprint"], r"^sha256:[0-9a-f]{64}$")
            self.assertEqual(len(plan["cohorts"]), 1)

    def test_stage3_excludes_ux_blocked_candidates(self) -> None:
        blocked = {
            "candidateId": "avd-pooled:Standard_D4as_v5",
            "target": "avd-pooled",
            "status": "priced",
            "opsOverheadTier": "azure-iaas-managed",
            "uxIsolationFitRank": 1,
            "sovereignFitRank": 1,
            "sizing": {"sku": "Standard_D4as_v5", "densityBasis": "prior"},
            "recurringMonthlyTco": 100.0,
            "uxGate": {
                "uxGateBlocked": True,
                "uxBlockReasons": ["memory-tight"],
                "remediationActions": ["Increase RAM headroom"],
                "downsizeStatus": "deferred-pending-ux-fix",
            },
        }
        unblocked = {
            "candidateId": "avd-pooled:Standard_D8as_v5",
            "target": "avd-pooled",
            "status": "priced",
            "opsOverheadTier": "azure-iaas-managed",
            "uxIsolationFitRank": 1,
            "sovereignFitRank": 1,
            "sizing": {"sku": "Standard_D8as_v5", "densityBasis": "prior"},
            "recurringMonthlyTco": 180.0,
            "uxGate": {
                "uxGateBlocked": False,
                "uxBlockReasons": [],
                "remediationActions": [],
                "downsizeStatus": "allowed",
            },
        }
        rec = select_stage3_pareto_and_recommendation([blocked, unblocked], user_count=20)
        self.assertEqual(rec["primaryCandidateId"], "avd-pooled:Standard_D8as_v5")
        self.assertEqual(rec["primaryStatus"], "priced")
        self.assertFalse(blocked["isParetoOptimal"])
        self.assertTrue(unblocked["isParetoOptimal"])
        self.assertIn("avd-pooled:Standard_D4as_v5", rec["runnerUpCandidateIds"])

        rec_all_blocked = select_stage3_pareto_and_recommendation([copy.deepcopy(blocked)], user_count=20)
        self.assertIsNone(rec_all_blocked["primaryCandidateId"])
        self.assertEqual(rec_all_blocked["primaryStatus"], "quote-required-only")
        self.assertEqual(rec_all_blocked["rationale"], "deferred-pending-ux-fix")
        self.assertEqual(rec_all_blocked["runnerUpCandidateIds"], ["avd-pooled:Standard_D4as_v5"])
        self.assertEqual(rec_all_blocked["quoteRequiredAlternatives"], [])

    def test_adr0074_wave1_audit_regressions(self) -> None:
        from scripts.sizing_cost_engine.canonical import EXACT_DOLLAR_KEYS

        # 1. EXACT_DOLLAR_KEYS includes breakEvenUtilizationPct & forStandingAllocatedInfo.
        self.assertIn("breakEvenUtilizationPct", EXACT_DOLLAR_KEYS)
        self.assertIn("forStandingAllocatedInfo", EXACT_DOLLAR_KEYS)

        # 2. normalize_nfc rejects lone surrogates and post-NFC duplicate keys.
        with self.assertRaises(BoundedJsonError):
            normalize_nfc("bad\ud800text")
        with self.assertRaises(BoundedJsonError):
            normalize_nfc({"cafe\u0301": 1, "caf\u00e9": 2})

        # 3. partialMinActiveCommitment includes non-AHUB Windows OS uplift + rate-inversion guard.
        vm = _make_synthetic_catalog()["regions"]["commercial:eastus2"]["vms"]["Standard_D8ads_v5"]
        res = compute_five_models(
            vm,
            total_hosts=10,
            active_host_hours=1800.0,
            ahub_eligible_attested=False,
            min_active_hosts=2,
        )
        ri1_hr = vm["ri1yTotal"]["value"] / 8760.0
        win_delta = vm["windowsPaygHourly"]["value"] - vm["ahbHourly"]["value"]
        floor_h = 2 * 730
        expected_partial = round_usd(
            floor_h * ri1_hr + win_delta * floor_h + (1800.0 - floor_h) * vm["windowsPaygHourly"]["value"]
        )
        self.assertEqual(res["models"]["ri1y"]["partialMinActiveCommitmentMonthlyUsd"], expected_partial)

        inv_vm = copy.deepcopy(vm)
        inv_vm["windowsPaygHourly"] = _m(0.20)
        inv_res = compute_five_models(inv_vm, total_hosts=4, active_host_hours=800.0, ahub_eligible_attested=False)
        self.assertEqual(inv_res["models"]["ri1y"]["status"], "unavailable")
        self.assertEqual(inv_res["models"]["ri1y"]["reason"], "rate-inversion")

        # 4. Repo catalog centralus: nz_leaked = $95.00/mo, ent_full_q4_e5_anf ANF floor = $604.00/mo, NAT includes PIP.
        repo_root = Path(__file__).resolve().parents[1]
        catalog = verify_and_load_catalog(
            repo_root / "data" / "pricing" / "retail-catalog.snapshot.json",
            repo_root / "data" / "pricing" / "retail-catalog.lock.json",
            now_utc="2026-12-28T12:00:00Z",
            strict_stale=True,
        )
        cus = catalog["regions"]["commercial:centralus"]
        nz_leaked = compute_for_standing_landing_zone("nz_leaked", cus, total_estate_hosts=0)
        self.assertEqual(nz_leaked["status"], "priced")
        self.assertFalse(nz_leaked["sentinelIncluded"])
        self.assertEqual(nz_leaked["fixedMiscMonthlyUsd"], 1.70)
        self.assertEqual(nz_leaked["components"]["publicIpStatic"], 3.65)
        self.assertEqual(nz_leaked["monthlyUsd"], 95.00)

        ent_full = compute_for_standing_landing_zone(
            "ent_full_q4_e5_anf", cus, total_estate_hosts=4, active_host_hours=720.0, default_routing="nat"
        )
        self.assertEqual(ent_full["status"], "priced")
        self.assertEqual(ent_full["components"]["anfPoolFloor"], 604.00)
        self.assertEqual(ent_full["components"]["publicIpStatic"], 3.65)
        self.assertEqual(ent_full["components"]["defenderForServers"], round_usd(720.0 * 0.0137))

        # 5. Dynamic excludedMeters & automatedHostPool (sessionHostConfigEnabled) partial-quote-required.
        plan = build_workload_plan(
            {
                "cloudEnvironment": "commercial",
                "region": "eastus2",
                "cohorts": [
                    {
                        "rawId": "shc-cohort",
                        "userCount": 20,
                        "peakConcurrentUsers": 15,
                        "sessionHostConfigEnabled": True,
                    }
                ],
            },
            _make_synthetic_catalog(),
        )
        excluded = plan["tcoDisclosure"]["excludedMeters"]
        self.assertIn("backup:not-modeled", excluded)
        self.assertIn("automatedHostPool:helperVm", excluded)
        pooled_cands = [c for c in plan["cohorts"][0]["candidates"] if c["target"] == "avd-pooled"]
        self.assertTrue(all(c["status"] == "partial-quote-required" for c in pooled_cands))
        self.assertTrue(
            all(c.get("statusReason") == "automated-host-pool-unmodeled-residual-meters" for c in pooled_cands)
        )

        # 6. CLI --out refuses .git working tree when --export-mode local-attach.
        from scripts.sizing_cost_engine.__main__ import main as cli_main

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            intake_path = root / "intake.json"
            intake_path.write_text(
                json.dumps({"cloudEnvironment": "commercial", "region": "centralus", "cohorts": [{"userCount": 20}]}),
                encoding="utf-8",
            )
            fake_git_repo = root / "repo"
            (fake_git_repo / ".git").mkdir(parents=True)
            rc = cli_main(
                [
                    "--intake", str(intake_path),
                    "--catalog", str(repo_root / "data" / "pricing" / "retail-catalog.snapshot.json"),
                    "--lock", str(repo_root / "data" / "pricing" / "retail-catalog.lock.json"),
                    "--now-utc", "2026-12-28T12:00:00Z",
                    "--export-mode", "local-attach",
                    "--out", str(fake_git_repo / "plan.json"),
                ]
            )
            self.assertEqual(rc, 2)

    def test_for_ent_full_anf_floor_subtracts_allocated_anf_gib(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        catalog = verify_and_load_catalog(
            repo_root / "data" / "pricing" / "retail-catalog.snapshot.json",
            repo_root / "data" / "pricing" / "retail-catalog.lock.json",
            now_utc="2026-12-28T12:00:00Z",
            strict_stale=True,
        )
        cus = catalog["regions"]["commercial:centralus"]
        r0 = compute_for_standing_landing_zone(
            "ent_full_q4_e5_anf", cus, total_estate_hosts=4, active_host_hours=720.0, allocated_anf_gib=0
        )
        r1 = compute_for_standing_landing_zone(
            "ent_full_q4_e5_anf", cus, total_estate_hosts=4, active_host_hours=720.0, allocated_anf_gib=1024
        )
        r2 = compute_for_standing_landing_zone(
            "ent_full_q4_e5_anf", cus, total_estate_hosts=4, active_host_hours=720.0, allocated_anf_gib=4096
        )
        self.assertEqual(r0["components"]["anfPoolFloor"], 604.00)
        self.assertEqual(r1["components"]["anfPoolFloor"], 453.00)
        self.assertEqual(r2["components"]["anfPoolFloor"], 0.00)


if __name__ == "__main__":
    unittest.main()
