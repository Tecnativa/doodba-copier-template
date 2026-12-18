import os
from pathlib import Path

import pytest
import yaml
from copier import run_copy
from plumbum.cmd import invoke

from .conftest import DEFAULT_ODOO_VERSION


@pytest.mark.parametrize(
    ("postgres_version", "pgdata", "volume"),
    (
        ("17", "/var/lib/postgresql/data", "/var/lib/postgresql/data"),
        ("18", "/var/lib/postgresql/18/docker", "/var/lib/postgresql"),
    ),
)
def test_postgres_data_volume_mount(
    cloned_template: Path,
    tmp_path: Path,
    postgres_version: str,
    pgdata: str,
    volume: str,
):
    run_copy(
        str(cloned_template),
        str(tmp_path),
        data={
            "odoo_version": DEFAULT_ODOO_VERSION,
            "postgres_version": postgres_version,
        },
        vcs_ref="HEAD",
        defaults=True,
        overwrite=True,
        unsafe=True,
    )
    db = yaml.safe_load((tmp_path / "common.yaml").read_text())["services"]["db"]
    assert db["environment"]["PGDATA"] == pgdata
    assert db["volumes"] == [f"db:{volume}"]
    assert not (tmp_path / "migrate-pgdata-volume.sh").exists()


@pytest.mark.parametrize(
    ("postgres_version", "expected_pgdata", "expected_volume"),
    (
        ("18", "/var/lib/postgresql/18/docker", "/var/lib/postgresql"),
        ("17", "/var/lib/postgresql/data", "/var/lib/postgresql/data"),
    ),
)
def test_postgres_18_pgdata_volume_migration(
    tmp_path: Path,
    cloned_template: Path,
    postgres_version,
    expected_pgdata,
    expected_volume,
):
    common = tmp_path / "common.yaml"
    common.write_text(
        "services:\n"
        "  db:\n"
        "    environment:\n"
        '      PGDATA: "/var/lib/postgresql/data"\n'
        "    volumes:\n"
        "      - db:/var/lib/postgresql/data\n"
    )
    (tmp_path / ".copier-answers.yml").write_text(
        f"postgres_version: '{postgres_version}'\n"
    )
    invoke(
        f"--search-root={cloned_template}",
        "--collection=migrations",
        "postgres-18-pgdata-volume",
        str(tmp_path),
        ".copier-answers.yml",
    )
    db = yaml.safe_load(common.read_text())["services"]["db"]
    assert db["environment"]["PGDATA"] == expected_pgdata
    assert db["volumes"] == [f"db:{expected_volume}"]
    script = tmp_path / "migrate-pgdata-volume.sh"
    if postgres_version == "18":
        assert script.is_file()
        assert os.access(script, os.X_OK)
    else:
        assert not script.exists()
