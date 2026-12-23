import os
from pathlib import Path

import pytest

from semantic_digital_twin.adapters.package_resolver import (
    PackageUriResolver,
    PrefixPathPackageLocator,
    ROSPackageDescription,
    ROSPackageLocator,
    ROSPackagePathLocator,
)
from semantic_digital_twin.exceptions import PackageResolutionError


def _make_package(base_directory, *segments):
    """
    :return: The path of a package share directory created under ``base_directory``.
    """
    package_directory = os.path.join(base_directory, *segments)
    os.makedirs(package_directory, exist_ok=True)
    return package_directory


# %% resolving install prefix layouts


class TestPrefixPathPackageLocator:
    """
    Resolution of a package name by searching install prefixes directly on disk.
    """

    def test_resolves_package_directory_from_ament_prefix_path(
        self, *, tmp_path, monkeypatch
    ):
        expected = _make_package(tmp_path, "some_package", "share", "some_package")
        monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path))
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        locator = PrefixPathPackageLocator()

        assert locator.resolve(package_name="some_package") == expected

    def test_resolves_package_directory_from_cmake_prefix_path(
        self, *, tmp_path, monkeypatch
    ):
        expected = _make_package(tmp_path, "some_package", "share", "some_package")
        monkeypatch.delenv("AMENT_PREFIX_PATH", raising=False)
        monkeypatch.setenv("CMAKE_PREFIX_PATH", str(tmp_path))
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        locator = PrefixPathPackageLocator()

        assert locator.resolve(package_name="some_package") == expected

    def test_resolves_merged_install_share_layout(self, *, tmp_path, monkeypatch):
        expected = _make_package(tmp_path, "share", "some_package")
        monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path))
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        locator = PrefixPathPackageLocator()

        assert locator.resolve(package_name="some_package") == expected

    def test_resolves_bare_package_directory(self, *, tmp_path, monkeypatch):
        expected = _make_package(tmp_path, "some_package")
        monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path))
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        locator = PrefixPathPackageLocator()

        assert locator.resolve(package_name="some_package") == expected

    def test_resolves_against_workspace_glob_under_home_directory(
        self, *, tmp_path, monkeypatch
    ):
        expected = _make_package(
            tmp_path, "robot_ws", "install", "some_package", "share", "some_package"
        )
        monkeypatch.delenv("AMENT_PREFIX_PATH", raising=False)
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path))

        locator = PrefixPathPackageLocator()

        assert locator.resolve(package_name="some_package") == expected

    def test_additional_prefixes_take_precedence_over_environment(
        self, *, tmp_path, monkeypatch
    ):
        environment_prefix = tmp_path / "from_environment"
        additional_prefix = tmp_path / "from_additional_prefixes"
        environment_match = _make_package(
            str(environment_prefix), "some_package", "share", "some_package"
        )
        additional_match = _make_package(
            str(additional_prefix), "some_package", "share", "some_package"
        )
        monkeypatch.setenv("AMENT_PREFIX_PATH", str(environment_prefix))
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        locator = PrefixPathPackageLocator(additional_prefixes=[str(additional_prefix)])

        assert locator.resolve(package_name="some_package") == additional_match
        assert additional_match != environment_match

    def test_raises_package_resolution_error_when_not_found_anywhere(
        self, *, tmp_path, monkeypatch
    ):
        monkeypatch.delenv("AMENT_PREFIX_PATH", raising=False)
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        locator = PrefixPathPackageLocator()

        with pytest.raises(PackageResolutionError) as error:
            locator.resolve(package_name="missing_package")
        assert error.value.package_name == "missing_package"


# %% resolving the entries of ROS_PACKAGE_PATH


def _make_ros_package(*, directory: Path, name: str) -> Path:
    """
    :return: The directory, holding a manifest that names it a package.
    """
    directory.mkdir(parents=True)
    manifest = directory / ROSPackageDescription.MANIFEST_FILE
    manifest.write_text(f"<package><name>{name}</name></package>")
    return directory


def _resolve_through_package_path(
    *, monkeypatch: pytest.MonkeyPatch, entries: list[Path], package_name: str
) -> Path:
    """
    :return: The directory found for the package when ``ROS_PACKAGE_PATH`` lists the
        entries.
    """
    monkeypatch.setenv(
        ROSPackageDescription.PACKAGE_PATH_VARIABLE,
        os.pathsep.join(str(entry) for entry in entries),
    )
    return Path(ROSPackagePathLocator().resolve(package_name=package_name))


class TestROSPackagePathLocator:
    """
    Resolution of a package name through the directories ``ROS_PACKAGE_PATH`` lists.
    """

    def test_resolves_a_package_inside_a_listed_workspace(
        self, *, tmp_path, monkeypatch
    ):
        package = _make_ros_package(
            directory=tmp_path / "some_package", name="some_package"
        )

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch, entries=[tmp_path], package_name="some_package"
        )

        assert resolved == package

    @pytest.mark.parametrize("directory_name", ["some_package", "ros-some_package"])
    def test_resolves_a_package_that_is_listed_itself(
        self, *, tmp_path, monkeypatch, directory_name
    ):
        package = _make_ros_package(
            directory=tmp_path / directory_name, name="some_package"
        )

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch, entries=[package], package_name="some_package"
        )

        assert resolved == package

    def test_a_package_whose_name_ends_with_the_wanted_name_is_passed_over(
        self, *, tmp_path, monkeypatch
    ):
        longer_name = _make_ros_package(
            directory=tmp_path / "other_some_package", name="other_some_package"
        )
        package = _make_ros_package(
            directory=tmp_path / "some_package", name="some_package"
        )

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch,
            entries=[longer_name, package],
            package_name="some_package",
        )

        assert resolved == package

    def test_a_package_takes_precedence_over_a_directory_only_called_like_it(
        self, *, tmp_path, monkeypatch
    ):
        repository = tmp_path / "some_package"
        package = _make_ros_package(
            directory=repository / "some_package", name="some_package"
        )

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch, entries=[repository], package_name="some_package"
        )

        assert resolved == package

    def test_a_directory_whose_manifest_states_no_name_goes_by_its_own(
        self, *, tmp_path, monkeypatch
    ):
        package = tmp_path / "some_package"
        package.mkdir()
        (package / ROSPackageDescription.MANIFEST_FILE).touch()

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch, entries=[package], package_name="some_package"
        )

        assert resolved == package

    @pytest.mark.parametrize("encoding", ["iso-8859-1", "utf-16"])
    def test_a_manifest_may_use_another_encoding_than_utf_8(
        self, *, tmp_path, monkeypatch, encoding
    ):
        package = tmp_path / "some_package"
        package.mkdir()
        manifest = package / ROSPackageDescription.MANIFEST_FILE
        manifest.write_text(
            f'<?xml version="1.0" encoding="{encoding}"?>'
            "<package><name>some_package</name><author>Jürgen</author></package>",
            encoding=encoding,
        )

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch, entries=[package], package_name="some_package"
        )

        assert resolved == package

    def test_a_name_in_a_comment_of_the_manifest_is_not_the_packages_name(
        self, *, tmp_path, monkeypatch
    ):
        package = tmp_path / "some_package"
        package.mkdir()
        manifest = package / ROSPackageDescription.MANIFEST_FILE
        manifest.write_text(
            "<package><!-- <name>old_name</name> --><name>some_package</name></package>"
        )

        resolved = _resolve_through_package_path(
            monkeypatch=monkeypatch, entries=[package], package_name="some_package"
        )

        assert resolved == package

    def test_raises_package_resolution_error_when_no_entry_holds_the_package(
        self, *, tmp_path, monkeypatch
    ):
        with pytest.raises(PackageResolutionError):
            _resolve_through_package_path(
                monkeypatch=monkeypatch,
                entries=[tmp_path],
                package_name="missing_package",
            )


# %% integration with the default resolver chain


class TestROSPackageLocatorDefaultChain:
    """
    The default locator chain closes the gap for every consumer that builds a resolver
    with no explicit configuration.
    """

    def test_default_chain_resolves_via_prefix_path_locator(
        self, *, tmp_path, monkeypatch
    ):
        expected = _make_package(tmp_path, "some_package", "share", "some_package")
        monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path))
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.delenv("ROS_PACKAGE_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        resolved = ROSPackageLocator().resolve(package_name="some_package")

        assert resolved == expected

    def test_package_uri_resolver_resolves_a_file_via_prefix_path(
        self, *, tmp_path, monkeypatch
    ):
        package_directory = _make_package(
            tmp_path, "some_package", "share", "some_package"
        )
        expected_file = os.path.join(package_directory, "model.urdf")
        with open(expected_file, "w") as file:
            file.write("<robot/>")
        monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path))
        monkeypatch.delenv("CMAKE_PREFIX_PATH", raising=False)
        monkeypatch.delenv("ROS_PACKAGE_PATH", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path / "empty_home"))

        resolved = PackageUriResolver().resolve(uri="package://some_package/model.urdf")

        assert resolved == expected_file
