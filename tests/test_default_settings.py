from pathlib import Path

import pytest
import yaml
from plumbum import local
from plumbum.cmd import git, invoke
from python_on_whales import DockerClient

from .conftest import PRE_COMMIT_CMD, SharedTemplate


class TestDefaultSettings(SharedTemplate):
    def test_default_settings(
        self,
        shared_project: Path,
    ):
        """Test that a template can be rendered from zero for each version."""

        # TODO When copier runs pre-commit before extracting diff, make sure
        # here that it works as expected
        Path(shared_project, "odoo", "auto", "addons").rmdir()
        Path(shared_project, "odoo", "auto").rmdir()
        git("add", ".")
        local[PRE_COMMIT_CMD]("run", "--all-files", "--show-diff-on-failure", retcode=1)
        git("commit", "-am", "Hello World")
        # Assert all compose files are valid
        for filename in ["prod.yaml", "test.yaml", "devel.yaml", "migration.yaml"]:
            DockerClient(compose_files=[filename]).compose.config()

    def test_pre_commit_autoinstall(
        self, shared_project: Path, supported_odoo_version: float
    ):
        """Test that pre-commit is automatically (un)installed in alien repos.

        This test is slower because it has to download and build OCI images and
        download git code, so it's only executed against these Odoo versions:

        - 10.0 because it's Python 2 and has no pre-commit configurations in OCA.
        - 13.0 because it's Python 3 and has pre-commit configurations in OCA.
        """
        if supported_odoo_version not in {10.0, 13.0}:
            pytest.skip("this test is only tested with other odoo versions")
        with (shared_project / "odoo" / "custom" / "src" / "addons.yaml").open(
            "w"
        ) as fd:
            yaml.dump({"server-tools": "*"}, fd)
        # User can download git code from any folder
        with local.cwd(shared_project / "odoo" / "custom" / "src" / "private"):
            invoke("git-aggregate")
        # Check pre-commit is properly (un)installed
        pre_commit_present = supported_odoo_version >= 13.0
        server_tools_git = (
            shared_project / "odoo" / "custom" / "src" / "server-tools" / ".git"
        )
        assert server_tools_git.is_dir()
        # Exits with 1 if Git has no pre-commit hook, whichever tool installed it
        with local.cwd(server_tools_git.parent):
            git("hook", "list", "pre-commit", retcode=0 if pre_commit_present else 1)
