from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_managed_batch as validator  # noqa: E402


class ManagedBatchContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.batch_id = "eurostat-managed-test"
        self.dataset_id = "eurostat-population-density"
        self.version = "2099.01.01-test"
        self.batch = Path(self.temporary.name) / "managed-batches" / self.batch_id
        self.release = self.batch / "datasets" / self.dataset_id / self.version
        self.release.mkdir(parents=True)
        configs = validator.read_contract(ROOT / "contracts" / "eurostat-datasets")
        config = next(item for item in configs if item["id"] == self.dataset_id)
        metadata = {
            "schema_version": "1.0",
            "id": self.dataset_id,
            "title": "Test managed Eurostat dataset",
            "description": "A complete synthetic managed release used for contract tests.",
            "category": "Tests",
            "publisher": "Eurostat",
            "source": "Eurostat test source",
            "source_url": "https://ec.europa.eu/eurostat/",
            "source_type": "official",
            "status": "official_source",
            "licence": {
                "id": "EC-REUSE-2011-833",
                "name": "European Commission reuse policy",
                "url": "https://ec.europa.eu/info/legal-notice_en",
                "attribution": "Source: Eurostat",
                "commercial_use": True,
                "attribution_required": True,
                "share_alike": False,
                "redistribution": True,
            },
            "methodology": "Synthetic test of the pinned managed Eurostat normalisation contract.",
            "geography": {"scheme": "NUTS", "version": "2024", "levels": [3]},
            "geographic_coverage": ["IT"],
            "temporal_frequency": "annual",
            "temporal_coverage": ["2024"],
            "indicators": [
                {
                    "id": "population-density",
                    "name": "Population density",
                    "unit": "inhabitants/km²",
                    "statistic": "annual_value",
                }
            ],
            "quality": {
                "score": 95,
                "coverage": 1,
                "coverage_by_level": {"3": 1},
                "countries_covered": 1,
                "countries_in_contract": 1,
                "observations": 1,
                "geographies": 1,
                "geographies_by_level": {"3": 1},
                "methodology_documented": True,
                "source_documented": True,
                "reproducible": True,
                "peer_reviews": 0,
                "community_votes": 0,
                "last_update": "2099-01-01",
            },
            "versions": [
                {
                    "version": self.version,
                    "published_at": "2099-01-01",
                    "notes": "Synthetic managed release.",
                    "immutable": True,
                }
            ],
            "created_at": "2099-01-01",
            "updated_at": "2099-01-01",
            "upstream": {
                "provider": "Eurostat",
                "dataset_code": config["dataset_code"],
                "api_base_url": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data",
                "filters": config["filters"],
            },
        }
        (self.release / "dataset.yaml").write_text(
            yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        columns = json.loads(
            (ROOT / "contracts" / "observations.columns.json").read_text(encoding="utf-8")
        )["columns"]
        with (self.release / "observations.csv").open(
            "w", encoding="utf-8", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerow(
                {
                    "dataset_id": self.dataset_id,
                    "indicator_id": "population-density",
                    "geo_scheme": "NUTS",
                    "geo_version": "2024",
                    "geo_level": "3",
                    "geo_code": "ITC11",
                    "period": "2024",
                    "value": "100",
                    "unit": "inhabitants/km²",
                    "statistic": "annual_value",
                    "sample_size": "",
                    "quality_flags": "",
                }
            )
        observations_digest = validator.sha256_file(self.release / "observations.csv")
        provenance = {
            "provider": "Eurostat",
            "dataset_code": config["dataset_code"],
            "query_url": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/demo_r_d3dens?format=JSON",
            "imported_at": "2099-01-01T00:00:00Z",
            "response_sha256": "0" * 64,
            "observations_sha256": observations_digest,
            "upstream_updated_at": "2099-01-01T00:00:00Z",
            "upstream_label": "Synthetic Eurostat response",
            "geography_levels": {"declared": [3], "available_upstream": [2, 3]},
            "normalisation": {
                "geography": "Only NUTS 2024 units are retained, at the declared levels.",
                "missing_values": "Missing upstream values remain absent.",
                "flags": "Upstream quality flags remain available.",
            },
        }
        (self.release / "provenance.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        artifacts = {
            name: validator.sha256_file(self.release / name)
            for name in sorted(validator.REQUIRED_FILES)
        }
        manifest = {
            "schema_version": "1.0",
            "batch_id": self.batch_id,
            "channel": "managed_public",
            "provider": "Eurostat",
            "generated_at": "2099-01-01T00:00:00Z",
            "geography": {"scheme": "NUTS", "version": "2024"},
            "source_config_sha256": validator.contract_sha256(
                ROOT / "contracts" / "eurostat-datasets"
            ),
            "datasets": [
                {
                    "dataset_id": self.dataset_id,
                    "version": self.version,
                    "previous_version": "2098.12.01",
                    "path": f"managed-batches/{self.batch_id}/datasets/{self.dataset_id}/{self.version}",
                    "observations": 1,
                    "artifact_sha256": artifacts,
                    "regression": {
                        "previous_observations": 1,
                        "current_observations": 1,
                        "added": 0,
                        "removed": 0,
                        "changed": 1,
                        "coverage_drop": 0,
                        "removed_observation_fraction": 0,
                        "failures": [],
                    },
                }
            ],
            "unchanged_datasets": [],
        }
        (self.batch / "batch.yaml").write_text(
            yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _validate(self) -> validator.ManagedBatchReport:
        report = validator.ManagedBatchReport()
        validator.verify_pinned_contracts(report.errors)
        validator.validate_managed_batch(self.batch, report)
        report.valid = not report.errors
        return report

    def test_valid_managed_batch_passes(self) -> None:
        report = self._validate()
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.datasets, 1)
        self.assertEqual(report.observations, 1)

    def _as_jrc(self) -> None:
        """Turn the fixture into a JRC batch: same release, the JRC's contracts."""
        dataset_id = "jrc-rioi"
        release = self.batch / "datasets" / dataset_id / self.version
        release.parent.mkdir(parents=True)
        self.release.rename(release)
        shutil.rmtree(self.batch / "datasets" / self.dataset_id)
        self.dataset_id, self.release = dataset_id, release
        metadata = yaml.safe_load((release / "dataset.yaml").read_text(encoding="utf-8"))
        metadata.update(id=dataset_id, publisher="European Commission, Joint Research Centre")
        metadata["upstream"] = {
            "provider": "JRC",
            "dataset_code": "RIOI",
            "api_base_url": "https://data.jrc.ec.europa.eu/sparql",
            "reference_url": "http://data.europa.eu/89h/4eb939d6-aaf2-4d9c-81ab-3cc9c9a83e25",
        }
        (release / "dataset.yaml").write_text(
            yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        observations = (release / "observations.csv").read_text(encoding="utf-8")
        (release / "observations.csv").write_text(
            observations.replace("eurostat-population-density", dataset_id), encoding="utf-8"
        )
        provenance = {
            "provider": "JRC",
            "dataset_code": "RIOI",
            "catalogue_record": metadata["upstream"]["reference_url"],
            "catalogue_title": "Regional Innovation Output Indicator",
            "catalogue_issued": "2099-01-01",
            "catalogue_modified": "2099-01-01",
            "distribution_url": "https://knowledge4policy.ec.europa.eu/dataset/k4p-dataset-81062_en",
            "licence_uri": "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0",
            "edition": "rioi_2099.xlsx",
            "source_url": "https://knowledge4policy.ec.europa.eu/sites/default/files/rioi_2099.xlsx",
            "source_sha256": "0" * 64,
            "config_sha256": "0" * 64,
            "imported_at": "2099-01-01T00:00:00Z",
            "observations_sha256": validator.sha256_file(release / "observations.csv"),
            "geography_levels": {"declared": [3], "available_upstream": [3]},
            "excluded_codes": {"count": 0, "in_contract_countries": []},
            "normalisation": {
                "geography": "Only NUTS 2024 units are retained, at the declared levels.",
                "missing_values": "Empty upstream cells remain absent.",
                "flags": "The JRC files carry no status flags.",
            },
        }
        (release / "provenance.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["provider"] = "JRC"
        manifest["source_config_sha256"] = validator.sha256_file(
            ROOT / "contracts" / "jrc-datasets.json"
        )
        entry = manifest["datasets"][0]
        entry["dataset_id"] = dataset_id
        entry["path"] = f"managed-batches/{self.batch_id}/datasets/{dataset_id}/{self.version}"
        entry["artifact_sha256"] = {
            name: validator.sha256_file(release / name)
            for name in sorted(validator.REQUIRED_FILES)
        }
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    def _as_ecb(self) -> None:
        """Turn the fixture into an ECB batch: same rows, the ECB's contracts."""
        dataset_id = "ecb-payments"
        release = self.batch / "datasets" / dataset_id / self.version
        release.parent.mkdir(parents=True)
        self.release.rename(release)
        shutil.rmtree(self.batch / "datasets" / self.dataset_id)
        self.dataset_id, self.release = dataset_id, release
        metadata = yaml.safe_load((release / "dataset.yaml").read_text(encoding="utf-8"))
        metadata.update(id=dataset_id, publisher="European Central Bank")
        metadata["upstream"] = {
            "provider": "ECB",
            "dataset_code": "PAY",
            "api_base_url": "https://data-api.ecb.europa.eu/service/",
            "reference_url": "https://data.ecb.europa.eu/data/datasets/PAY",
        }
        (release / "dataset.yaml").write_text(
            yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        observations = (release / "observations.csv").read_text(encoding="utf-8")
        (release / "observations.csv").write_text(
            observations.replace("eurostat-population-density", dataset_id), encoding="utf-8"
        )
        provenance = {
            "provider": "ECB",
            "dataset_code": "PAY",
            "licence_uri": "https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html",
            "source_url": "https://data-api.ecb.europa.eu/service/data/PAY/A.AT.W0.TOTL.1._Z.N.PN?format=csvdata",
            "source_sha256": "0" * 64,
            "config_sha256": "0" * 64,
            "imported_at": "2099-01-01T00:00:00Z",
            "observations_sha256": validator.sha256_file(release / "observations.csv"),
            "series": 1,
            "observation_statuses": {"A": 1},
            "geography_levels": {"declared": [0], "available_upstream": [0]},
            "excluded_codes": {"count": 0, "in_contract_countries": []},
            "normalisation": {
                "geography": "Country codes kept as published, GR stored as EL.",
                "missing_values": "Missing and confidential observations remain absent.",
                "flags": "OBS_STATUS E is carried as e, A as no flag.",
                "units": "Values copied as published; UNIT_MULT checked, never applied.",
            },
        }
        (release / "provenance.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["provider"] = "ECB"
        manifest["source_config_sha256"] = validator.sha256_file(
            ROOT / "contracts" / "ecb-datasets.json"
        )
        entry = manifest["datasets"][0]
        entry["dataset_id"] = dataset_id
        entry["path"] = f"managed-batches/{self.batch_id}/datasets/{dataset_id}/{self.version}"
        entry["artifact_sha256"] = {
            name: validator.sha256_file(release / name)
            for name in sorted(validator.REQUIRED_FILES)
        }
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    def _as_worldbank(self, licence: str = "CC BY-4.0") -> None:
        """Turn the fixture into a World Bank batch: same rows, the World Bank's contracts."""
        dataset_id = "wb-new-businesses"
        release = self.batch / "datasets" / dataset_id / self.version
        release.parent.mkdir(parents=True)
        self.release.rename(release)
        shutil.rmtree(self.batch / "datasets" / self.dataset_id)
        self.dataset_id, self.release = dataset_id, release
        metadata = yaml.safe_load((release / "dataset.yaml").read_text(encoding="utf-8"))
        metadata.update(id=dataset_id, publisher="World Bank")
        metadata["upstream"] = {
            "provider": "WorldBank",
            "dataset_code": "WDI",
            "api_base_url": "https://api.worldbank.org/v2/",
            "reference_url": "https://www.worldbank.org/en/programs/entrepreneurship",
        }
        (release / "dataset.yaml").write_text(
            yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        observations = (release / "observations.csv").read_text(encoding="utf-8")
        (release / "observations.csv").write_text(
            observations.replace("eurostat-population-density", dataset_id), encoding="utf-8"
        )
        base = "https://api.worldbank.org/v2/"
        provenance = {
            "provider": "WorldBank",
            "dataset_code": "WDI",
            "licence_uri": "https://datacatalog.worldbank.org/public-licenses#cc-by",
            "source_url": base,
            "source_sha256": "0" * 64,
            "config_sha256": "0" * 64,
            "imported_at": "2099-01-01T00:00:00Z",
            "observations_sha256": validator.sha256_file(release / "observations.csv"),
            "series": [
                {
                    "code": "IC.BUS.NDNS.ZS",
                    "data_url": f"{base}country/all/indicator/IC.BUS.NDNS.ZS?source=2",
                    "data_sha256": "1" * 64,
                    "metadata_url": f"{base}sources/2/series/IC.BUS.NDNS.ZS/metadata?format=json",
                    "metadata_sha256": "2" * 64,
                    "licence": licence,
                    "source": "Entrepreneurship Database, World Bank (WB)",
                    "last_updated": "2026-11-11",
                }
            ],
            "geography_levels": {"declared": [0], "available_upstream": [0]},
            "excluded_codes": {"count": 0, "in_contract_countries": []},
            "normalisation": {
                "geography": "ISO alpha-3 codes converted to NUTS, aggregates left out.",
                "missing_values": "Years without a value remain absent.",
                "flags": "No status on any configured series; none added.",
                "units": "Values copied as published, in the unit of the series.",
            },
        }
        (release / "provenance.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["provider"] = "WorldBank"
        manifest["source_config_sha256"] = validator.sha256_file(
            ROOT / "contracts" / "worldbank-datasets.json"
        )
        entry = manifest["datasets"][0]
        entry["dataset_id"] = dataset_id
        entry["path"] = f"managed-batches/{self.batch_id}/datasets/{dataset_id}/{self.version}"
        entry["artifact_sha256"] = {
            name: validator.sha256_file(release / name)
            for name in sorted(validator.REQUIRED_FILES)
        }
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    def _edit_manifest(self, **changes: object) -> None:
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest.update(changes)
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    def test_a_contract_split_by_table_is_pinned_by_the_list_of_its_files(self) -> None:
        folder = Path(self.temporary.name) / "eurostat-datasets"
        folder.mkdir()
        for name, entry in (("ilc_li02", "b"), ("nrg_bal_c", "a")):
            (folder / f"{name}.json").write_text(json.dumps([{"id": entry}]), encoding="utf-8")
        self.assertEqual([item["id"] for item in validator.read_contract(folder)], ["b", "a"])
        listing = "".join(
            f"{validator.sha256_file(folder / name)}  {name}\n"
            for name in ("ilc_li02.json", "nrg_bal_c.json")
        )
        pinned = validator.contract_sha256(folder)
        self.assertEqual(pinned, hashlib.sha256(listing.encode()).hexdigest())
        # One table more, one less, one moved to another name: each is another contract.
        (folder / "ilc_li02.json").rename(folder / "ilc_li03.json")
        self.assertNotEqual(validator.contract_sha256(folder), pinned)

    def test_a_jrc_batch_passes_with_the_jrc_contracts(self) -> None:
        self._as_jrc()
        report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_a_jrc_batch_cannot_carry_the_eurostat_configuration(self) -> None:
        self._as_jrc()
        self._edit_manifest(
            source_config_sha256=validator.contract_sha256(ROOT / "contracts" / "eurostat-datasets")
        )
        report = self._validate()
        self.assertIn("batch.yaml: JRC source configuration is not the pinned contract", report.errors)

    def test_a_eurostat_dataset_is_refused_in_a_jrc_batch(self) -> None:
        self._edit_manifest(
            provider="JRC",
            source_config_sha256=validator.sha256_file(ROOT / "contracts" / "jrc-datasets.json"),
        )
        report = self._validate()
        self.assertIn(
            "eurostat-population-density: dataset is not in the pinned JRC configuration",
            report.errors,
        )

    def test_a_jrc_release_must_name_the_jrc_upstream(self) -> None:
        self._as_jrc()
        metadata_path = self.release / "dataset.yaml"
        metadata = yaml.safe_load(metadata_path.read_text(encoding="utf-8"))
        metadata["upstream"]["provider"] = "Eurostat"
        metadata_path.write_text(
            yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["datasets"][0]["artifact_sha256"]["dataset.yaml"] = validator.sha256_file(
            metadata_path
        )
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
        report = self._validate()
        self.assertIn("jrc-rioi: managed JRC data must be an official source", report.errors)

    def test_an_ecb_batch_passes_with_the_ecb_contracts(self) -> None:
        self._as_ecb()
        report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_an_ecb_batch_cannot_carry_the_jrc_configuration(self) -> None:
        self._as_ecb()
        self._edit_manifest(
            source_config_sha256=validator.sha256_file(ROOT / "contracts" / "jrc-datasets.json")
        )
        report = self._validate()
        self.assertIn("batch.yaml: ECB source configuration is not the pinned contract", report.errors)

    def test_an_ecb_provenance_with_an_unknown_status_is_refused(self) -> None:
        self._as_ecb()
        provenance_path = self.release / "provenance.json"
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        provenance["observation_statuses"] = {"P": 1}
        provenance_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["datasets"][0]["artifact_sha256"]["provenance.json"] = validator.sha256_file(
            provenance_path
        )
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
        report = self._validate()
        self.assertFalse(report.valid)

    def _rewrite_ecb_provenance(self, **changes: object) -> None:
        provenance_path = self.release / "provenance.json"
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        provenance.update(changes)
        provenance_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["datasets"][0]["artifact_sha256"]["provenance.json"] = validator.sha256_file(
            provenance_path
        )
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    def test_an_ecb_projection_records_its_exercise(self) -> None:
        """MPD publishes the projected years (F) of the latest exercise only."""
        self._as_ecb()
        projection = {
            "exercise": "G26",
            "base_period": "2025",
            "observed_left_out": 693,
            "beyond_horizon": 0,
        }
        self._rewrite_ecb_provenance(observation_statuses={"F": 1}, projection=projection)
        report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_an_ecb_projection_with_a_malformed_exercise_is_refused(self) -> None:
        self._as_ecb()
        projection = {
            "exercise": "June 2026",
            "base_period": "2025",
            "observed_left_out": 0,
            "beyond_horizon": 0,
        }
        self._rewrite_ecb_provenance(observation_statuses={"F": 1}, projection=projection)
        report = self._validate()
        self.assertFalse(report.valid)

    def test_a_world_bank_batch_passes_with_the_world_bank_contracts(self) -> None:
        self._as_worldbank()
        report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_a_world_bank_series_under_another_licence_is_refused(self) -> None:
        self._as_worldbank(licence="CC BY-NC 4.0")
        report = self._validate()
        self.assertFalse(report.valid)

    def test_an_unknown_provider_is_refused(self) -> None:
        self._edit_manifest(provider="OECD")
        report = self._validate()
        self.assertIn("batch.yaml: provider is not allowed for managed intake", report.errors)

    def test_the_community_release_limit_does_not_bind_a_managed_batch(self) -> None:
        """population-structure has 1,032,709 rows; the community lane stops at 250,000."""
        import validate_submission

        community = dict(validate_submission.contract_limits())
        with patch.object(
            validate_submission,
            "contract_limits",
            return_value={**community, "maximum_observations": 0},
        ):
            report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_a_release_above_the_managed_limit_is_refused(self) -> None:
        limits = dict(validator.managed_limits())
        with patch.object(
            validator, "managed_limits", return_value={**limits, "maximum_release_observations": 0}
        ):
            report = self._validate()
        self.assertIn("observations.csv: exceeds 0 observations", report.errors)

    def test_manifest_artifact_checksum_mismatch_is_rejected(self) -> None:
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        manifest["datasets"][0]["artifact_sha256"]["observations.csv"] = "f" * 64
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
        report = self._validate()
        self.assertTrue(any("artifact checksums" in item for item in report.errors))

    def _add_references(self, observations_sha256: str | None = None) -> None:
        values = (
            "dataset_id,indicator_id,reference_code,period,value,unit,statistic,quality_flags\n"
            f"{self.dataset_id},population-density,EU27_2020,2024,109.7,inhabitants/km²,"
            "annual_value,\n"
        )
        (self.release / "references.csv").write_text(values, encoding="utf-8")
        provenance = {
            "provider": "Eurostat",
            "dataset_id": self.dataset_id,
            "release_version": self.version,
            "observations_sha256": observations_sha256
            or validator.sha256_file(self.release / "observations.csv"),
            "references_sha256": validator.sha256_file(self.release / "references.csv"),
        }
        (self.release / "references.provenance.json").write_text(
            json.dumps(provenance), encoding="utf-8"
        )
        self._rewrite_entry(
            references={
                "values": 1,
                "sha256": {
                    name: validator.sha256_file(self.release / name)
                    for name in validator.REFERENCE_FILES
                },
            }
        )

    def test_declared_reference_values_pass(self) -> None:
        self._add_references()
        report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_reference_values_read_with_other_observations_are_rejected(self) -> None:
        self._add_references(observations_sha256="0" * 64)
        report = self._validate()
        self.assertTrue(any("this release's observations" in item for item in report.errors))

    def test_undeclared_reference_files_are_rejected(self) -> None:
        (self.release / "references.csv").write_text("x\n", encoding="utf-8")
        report = self._validate()
        self.assertTrue(any("undeclared files" in item for item in report.errors))

    def _rewrite_entry(self, **changes: object) -> None:
        manifest_path = self.batch / "batch.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        entry = manifest["datasets"][0]
        regression = changes.pop("regression", {})
        entry.update(changes)
        entry["regression"].update(regression)
        manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    def _first_release(self, **regression: object) -> dict[str, object]:
        return {
            "first_release": True,
            "previous_observations": 0,
            "current_observations": 1,
            "added": 1,
            "removed": 0,
            "changed": 0,
            **regression,
        }

    def test_a_first_release_passes_with_a_null_predecessor(self) -> None:
        """A dataset registered in the core and never published enters here.

        The contract used to require `previous_version` as a string, so the
        managed channel could refresh a dataset but never publish its first
        release: the only way in was around the channel.
        """
        self._rewrite_entry(previous_version=None, regression=self._first_release())
        report = self._validate()
        self.assertTrue(report.valid, report.errors)

    def test_a_null_predecessor_must_declare_a_first_release(self) -> None:
        self._rewrite_entry(
            previous_version=None, regression=self._first_release(first_release=False)
        )
        self.assertFalse(self._validate().valid)

    def test_a_first_release_has_nothing_to_remove(self) -> None:
        self._rewrite_entry(previous_version=None, regression=self._first_release(removed=1))
        self.assertFalse(self._validate().valid)

    def test_a_release_with_a_predecessor_cannot_claim_to_be_first(self) -> None:
        self._rewrite_entry(regression={"first_release": True})
        self.assertFalse(self._validate().valid)


if __name__ == "__main__":
    unittest.main()
