"""Unit tests for package-manager adapters using mocked command output."""

import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.package_managers.apt_dpkg import DebManager
from backend.package_managers.appimage import AppImageManager, _is_appimage_file
from backend.package_managers.base import PackageManager
from backend.package_managers.flatpak import FlatpakManager
from backend.package_managers.pacman import PacmanManager
from backend.package_managers.rpm_dnf import RpmManager
from backend.package_managers.snap import SnapManager
from backend.uninstall import build_batch_uninstall, build_uninstall_command


APPIMAGE_HEADER = b"\x7fELF\x02\x01\x01\x00AI\x02" + b"\x00" * 32


def proc(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def make_appimage(path: Path, valid=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    header = APPIMAGE_HEADER if valid else b"\x7fELF\x02\x01\x01\x00NO\x02" + b"\x00" * 32
    path.write_bytes(header + b"payload")
    path.chmod(0o755)
    return path


class RpmManagerTests(unittest.TestCase):
    def test_detect_packages(self):
        output = (
            "firefox\t128.0\t1.fc44\tx86_64\t123456\tWeb browser\t"
            "1700000000\tMozilla\tfirefox-128.0-1.fc44.src.rpm\n"
        )
        with patch("backend.package_managers.rpm_dnf.run_command", return_value=proc(output)):
            packages = RpmManager().detect_packages()
        pkg = packages["firefox"]
        self.assertEqual(pkg["version"], "128.0")
        self.assertEqual(pkg["size"], 123456)
        self.assertEqual(pkg["summary"], "Web browser")
        self.assertEqual(pkg["source_package"], "firefox-128.0-1.fc44.src.rpm")

    def test_removal_prefers_dnf(self):
        with patch(
            "backend.package_managers.rpm_dnf.shutil.which",
            side_effect=lambda tool: "/usr/bin/dnf" if tool == "dnf" else None,
        ):
            argv = RpmManager().removal_argv(
                {"package_id": "firefox"}, ["thunderbird"]
            )
        self.assertEqual(
            argv, ["sudo", "dnf", "remove", "firefox", "thunderbird"]
        )

    def test_removal_falls_back_to_rpm(self):
        with patch("backend.package_managers.rpm_dnf.shutil.which", return_value=None):
            argv = RpmManager().removal_argv({"package_id": "firefox"})
        self.assertEqual(argv, ["sudo", "rpm", "-e", "firefox"])

    def test_related_packages_only_desktop_apps(self):
        apps = [
            {
                "source": "rpm", "package_id": "firefox", "name": "Firefox",
                "source_package": "firefox.src.rpm", "size": 100, "summary": "Web browser",
            },
            {
                "source": "rpm", "package_id": "thunderbird", "name": "Thunderbird",
                "source_package": "firefox.src.rpm", "size": 200, "summary": "Mail",
            },
            {
                "source": "rpm", "package_id": "unrelated", "name": "Other",
                "source_package": "other.src.rpm", "size": 400, "summary": "Other",
            },
        ]
        with patch("backend.package_managers.rpm_dnf.run_command") as run_mock:
            related = RpmManager().related_packages(
                {"source": "rpm", "package_id": "firefox", "source_package": "firefox.src.rpm"},
                apps,
            )
        run_mock.assert_not_called()
        self.assertEqual([item["name"] for item in related], ["thunderbird"])
        self.assertEqual(related[0]["size"], 200)

    def test_batch_owners_resolve_in_one_query(self):
        owned = Path("/usr/share/applications/firefox.desktop")
        unowned = Path("/usr/share/applications/mine.desktop")
        unknown = Path("/usr/share/applications/other.desktop")
        entries = [(owned, {}, "firefox"), (unowned, {}, "mine"), (unknown, {}, "other")]
        output = (
            "firefox\n"
            f"file {unowned} is not owned by any package\n"
            "not-installed\n"
        )
        with patch(
            "backend.package_managers.rpm_dnf.run_command",
            return_value=proc(output, returncode=2),
        ) as run_mock:
            owners = RpmManager().resolve_owners(entries, {"firefox": {}})
        self.assertEqual(run_mock.call_count, 1)
        self.assertEqual(owners[owned], "firefox")
        self.assertIsNone(owners[unowned])
        self.assertIsNone(owners[unknown])

    def test_batch_owner_parse_error_falls_back_per_file(self):
        first = Path("/usr/share/applications/a.desktop")
        second = Path("/usr/share/applications/b.desktop")
        entries = [(first, {}, "a"), (second, {}, "b")]
        responses = [
            proc("unexpected output\n"),
            proc("firefox\n"),
            proc("thunderbird\n"),
        ]
        with patch(
            "backend.package_managers.rpm_dnf.run_command",
            side_effect=responses,
        ) as run_mock:
            owners = RpmManager().resolve_owners(
                entries, {"firefox": {}, "thunderbird": {}}
            )
        self.assertEqual(run_mock.call_count, 3)
        self.assertEqual(owners[first], "firefox")
        self.assertEqual(owners[second], "thunderbird")


class DebManagerTests(unittest.TestCase):
    def test_detect_packages(self):
        output = (
            "firefox\t128.0\tamd64\t250000\tWeb browser\tinstall ok installed\n"
            "old-config\t1.0\tall\t4\tOld\tdeinstall ok config-files\n"
        )
        with patch("backend.package_managers.apt_dpkg.run_command", return_value=proc(output)):
            packages = DebManager().detect_packages()
        self.assertIn("firefox", packages)
        self.assertNotIn("old-config", packages)
        self.assertEqual(packages["firefox"]["size"], 250000 * 1024)
        self.assertEqual(packages["firefox"]["summary"], "Web browser")

    def test_detect_falls_back_without_summary(self):
        responses = [
            proc(returncode=1),
            proc("firefox\t128.0\tamd64\t250000\tinstall ok installed\n"),
        ]
        with patch(
            "backend.package_managers.apt_dpkg.run_command", side_effect=responses
        ):
            packages = DebManager().detect_packages()
        self.assertEqual(packages["firefox"]["summary"], "")
        self.assertEqual(packages["firefox"]["version"], "128.0")

    def test_owner_and_removal(self):
        with patch(
            "backend.package_managers.apt_dpkg.run_command",
            return_value=proc("firefox: /usr/share/applications/firefox.desktop\n"),
        ):
            owner = DebManager().owner_of_file(Path("/usr/share/applications/firefox.desktop"))
        self.assertEqual(owner, "firefox")

    def test_batch_owners_resolve_in_one_query(self):
        one = Path("/usr/share/applications/firefox.desktop")
        two = Path("/usr/share/applications/shared.desktop")
        unowned = Path("/home/user/.local/share/applications/mine.desktop")
        entries = [(one, {}, "firefox"), (two, {}, "shared"), (unowned, {}, "mine")]
        output = (
            f"firefox: {one}\n"
            f"pkg-a, pkg-b: {two}\n"
        )
        with patch(
            "backend.package_managers.apt_dpkg.run_command",
            return_value=proc(output, returncode=1),
        ) as run_mock:
            owners = DebManager().resolve_owners(
                entries, {"firefox": {}, "pkg-a": {}}
            )
        self.assertEqual(run_mock.call_count, 1)
        self.assertEqual(owners[one], "firefox")
        self.assertEqual(owners[two], "pkg-a")
        self.assertIsNone(owners[unowned])

        with patch(
            "backend.package_managers.apt_dpkg.shutil.which",
            side_effect=lambda tool: f"/usr/bin/{tool}" if tool in ("apt", "apt-get") else None,
        ):
            argv = DebManager().removal_argv({"package_id": "firefox"})
        self.assertEqual(argv, ["sudo", "apt", "remove", "firefox"])


class PacmanManagerTests(unittest.TestCase):
    def test_detect_packages(self):
        output = (
            "Name            : firefox\n"
            "Version         : 135.0-1\n"
            "Architecture    : x86_64\n"
            "Installed Size  : 206.37 MiB\n"
            "Install Date    : Tue 15 Oct 2024 10:00:00 AM IST\n"
            "Packager        : Arch Linux\n"
            "Description     : Fast web browser\n"
            "\n"
            "Name            : nano\n"
            "Version         : 8.2-1\n"
            "Architecture    : x86_64\n"
            "Installed Size  : 1.00 MiB\n"
            "Description     : Text editor\n"
        )
        with patch("backend.package_managers.pacman.run_command", return_value=proc(output)):
            packages = PacmanManager().detect_packages()
        self.assertEqual(len(packages), 2)
        self.assertAlmostEqual(packages["firefox"]["size"], 206.37 * 1024 ** 2, delta=1024)
        self.assertEqual(packages["firefox"]["summary"], "Fast web browser")
        self.assertGreater(packages["firefox"]["install_time"], 0)
        self.assertEqual(packages["nano"]["vendor"], "")

    def test_owner_falls_back_to_Qo(self):
        responses = [proc(returncode=1), proc("/usr/share/applications/x.desktop is owned by x 1.0-1\n")]
        with patch(
            "backend.package_managers.pacman.run_command", side_effect=responses
        ):
            owner = PacmanManager().owner_of_file(Path("/usr/share/applications/x.desktop"))
        self.assertEqual(owner, "x")

    def test_batch_owners_resolve_in_one_query(self):
        one = Path("/usr/share/applications/firefox.desktop")
        unowned = Path("/usr/share/applications/mine.desktop")
        entries = [(one, {}, "firefox"), (unowned, {}, "mine")]
        output = f"{one} is owned by firefox 135.0-1\n"
        with patch(
            "backend.package_managers.pacman.run_command",
            return_value=proc(output, returncode=1),
        ) as run_mock:
            owners = PacmanManager().resolve_owners(entries, {"firefox": {}})
        self.assertEqual(run_mock.call_count, 1)
        self.assertEqual(owners[one], "firefox")
        self.assertIsNone(owners[unowned])

    def test_removal(self):
        argv = PacmanManager().removal_argv({"package_id": "firefox"})
        self.assertEqual(argv, ["sudo", "pacman", "-R", "firefox"])


class SnapManagerTests(unittest.TestCase):
    def test_detect_packages(self):
        output = (
            "Name    Version   Rev   Tracking       Publisher   Notes\n"
            "firefox 128.0     4567  latest/stable  mozilla✓    -\n"
        )
        with patch("backend.package_managers.snap.run_command", return_value=proc(output)):
            packages = SnapManager().detect_packages()
        self.assertEqual(packages["firefox"]["version"], "128.0")
        self.assertEqual(packages["firefox"]["vendor"], "mozilla✓")

    def test_resolve_owner_from_path_and_exec(self):
        manager = SnapManager()
        packages = {"firefox": {}, "code": {}}
        self.assertEqual(
            manager.resolve_owner(
                Path("/var/lib/snapd/desktop/applications/firefox_firefox.desktop"),
                {"Exec": "/snap/bin/firefox"},
                packages,
                "firefox_firefox",
            ),
            "firefox",
        )
        self.assertEqual(
            manager.resolve_owner(
                Path("/usr/share/applications/code.desktop"),
                {"Exec": "env FOO=1 /snap/bin/code --unity-launch"},
                packages,
                "code",
            ),
            "code",
        )

    def test_removal(self):
        argv = SnapManager().removal_argv({"package_id": "firefox"})
        self.assertEqual(argv, ["sudo", "snap", "remove", "firefox"])


class FlatpakManagerTests(unittest.TestCase):
    def test_detect_packages(self):
        list_output = (
            "org.mozilla.firefox\tFirefox\t128.0\tstable\tflathub\tsystem\tapp/org.mozilla.firefox/x86_64/stable\n"
        )
        info_output = (
            "Installed Size: 250.0 MB\n"
            "Summary: Web browser\n"
            "Installation: system\n"
        )

        def fake_run(args, timeout=30):
            if args[1] == "list":
                return proc(list_output)
            return proc(info_output)

        with patch("backend.package_managers.flatpak.run_command", side_effect=fake_run):
            packages = FlatpakManager().detect_packages()
        app = packages["org.mozilla.firefox"]
        self.assertEqual(app["version"], "128.0")
        self.assertEqual(app["size"], int(250 * 1024 * 1024))
        self.assertEqual(app["summary"], "Web browser")

    def test_resolve_owner(self):
        manager = FlatpakManager()
        packages = {"org.mozilla.firefox": {}, "org.gnome.Calculator": {}}
        self.assertEqual(
            manager.resolve_owner(
                Path("/var/lib/flatpak/exports/share/applications/org.mozilla.firefox.desktop"),
                {"Exec": "/usr/bin/flatpak run --branch=stable org.mozilla.firefox"},
                packages,
                "org.mozilla.firefox",
            ),
            "org.mozilla.firefox",
        )
        self.assertEqual(
            manager.resolve_owner(
                Path("/usr/share/applications/unknown.desktop"),
                {"Exec": "/usr/bin/gedit"},
                packages,
                "unknown",
            ),
            None,
        )


class AppImageManagerTests(unittest.TestCase):
    def test_signature_check_rejects_renamed_non_appimage(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = make_appimage(Path(tmp) / "Good.AppImage")
            bad = make_appimage(Path(tmp) / "Fake.AppImage", valid=False)
            self.assertTrue(_is_appimage_file(good))
            self.assertFalse(_is_appimage_file(bad))

    def test_scan_finds_appimages_and_skips_hidden(self):
        from backend.package_managers import appimage as appimage_module

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = make_appimage(root / "Applications" / "My App.AppImage")
            nested = make_appimage(root / "Applications" / "Nested" / "Other.AppImage")
            make_appimage(root / "Applications" / ".hidden.AppImage")
            make_appimage(root / "Applications" / "Fake.AppImage", valid=False)
            with patch.object(
                appimage_module,
                "_scan_directories",
                return_value=[(root / "Applications", 2)],
            ):
                packages = AppImageManager().detect_packages()
        keys = set(packages)
        self.assertEqual(keys, {str(first.resolve()), str(nested.resolve())})
        pkg = packages[str(first.resolve())]
        self.assertEqual(pkg["name"], "My App")
        self.assertEqual(pkg["size"], len(APPIMAGE_HEADER) + len(b"payload"))

    def test_resolve_owner_parses_quoted_exec_with_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = make_appimage(Path(tmp) / "My App.AppImage")
            manager = AppImageManager()
            owner = manager.resolve_owner(
                Path(tmp) / "my-app.desktop",
                {
                    "Exec": f'env BAMF_DESKTOP_FILE_HINT=/tmp/x "{image}" %U',
                },
                {},
                "my-app",
            )
            self.assertEqual(owner, str(image.resolve()))

            bad = make_appimage(Path(tmp) / "Fake.AppImage", valid=False)
            self.assertIsNone(
                manager.resolve_owner(
                    Path(tmp) / "fake.desktop",
                    {"Exec": str(bad)},
                    {},
                    "fake",
                )
            )

    def test_metadata_and_unlisted_applications(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = make_appimage(Path(tmp) / "Tool.AppImage")
            key = str(image.resolve())
            manager = AppImageManager()
            entry = {
                "Name": "Tool",
                "Comment": "Handy tool",
                "X-AppImage-Version": "2.5",
            }
            pkg = manager.metadata_for(key, Path(tmp) / "tool.desktop", entry, {})
            self.assertEqual(pkg["version"], "2.5")
            self.assertEqual(pkg["summary"], "Handy tool")
            self.assertEqual(pkg["location"], key)

            unlisted = manager.unlisted_applications({key: pkg}, set())
            self.assertEqual(len(unlisted), 1)
            self.assertEqual(unlisted[0]["source"], "appimage")
            self.assertEqual(unlisted[0]["source_label"], "AppImage")
            self.assertEqual(unlisted[0]["package_id"], key)
            self.assertEqual(manager.unlisted_applications({key: pkg}, {key}), [])

    def test_removal_command_and_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = make_appimage(Path(tmp) / "My App.AppImage")
            key = str(image.resolve())
            manager = AppImageManager()
            self.assertTrue(manager.is_valid_package_name(key))
            self.assertFalse(manager.is_valid_package_name("/etc/passwd"))

            app = {"source": "appimage", "package_id": key}
            with patch("backend.package_managers.appimage.shutil.which", return_value="/usr/bin/gio"):
                command = build_uninstall_command(app)
            self.assertEqual(command, f"gio trash -- {key!r}")

            with patch("backend.package_managers.appimage.shutil.which", return_value=None):
                self.assertEqual(
                    build_uninstall_command(app),
                    f"rm -- {key!r}",
                )
            self.assertEqual(
                build_uninstall_command(
                    {"source": "appimage", "package_id": "/etc/passwd"}
                ),
                "",
            )


class AppImageDesktopTests(unittest.TestCase):
    def test_desktop_entry_and_unlisted_appimage_are_merged(self):
        from backend import desktop
        from backend.package_managers import appimage as appimage_module

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deskdir = root / "desktop"
            appdir = root / "apps"
            deskdir.mkdir()
            listed = make_appimage(appdir / "My App.AppImage")
            orphan = make_appimage(appdir / "Orphan.AppImage")
            (deskdir / "myapp.desktop").write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=My App\n"
                f'Exec="{listed}" %U\n'
                "X-AppImage-Version=3.1\n",
                encoding="utf-8",
            )
            with patch.object(desktop, "_application_directories", return_value=[deskdir]):
                with patch.object(desktop, "available_managers", return_value=[AppImageManager()]):
                    with patch.object(
                        appimage_module,
                        "_scan_directories",
                        return_value=[(appdir, 2)],
                    ):
                        apps = desktop.detect_desktop_applications()

        by_name = {app["name"]: app for app in apps}
        self.assertEqual(set(by_name), {"My App", "Orphan"})
        self.assertEqual(by_name["My App"]["source"], "appimage")
        self.assertEqual(by_name["My App"]["source_label"], "AppImage")
        self.assertEqual(by_name["My App"]["version"], "3.1")
        self.assertEqual(by_name["My App"]["location"], str(listed.resolve()))
        self.assertEqual(by_name["Orphan"]["package_id"], str(orphan.resolve()))
        self.assertEqual(len(apps), 2)


class UninstallCommandTests(unittest.TestCase):
    def test_rpm_command_and_injection_guard(self):
        with patch(
            "backend.package_managers.rpm_dnf.shutil.which",
            side_effect=lambda tool: "/usr/bin/dnf" if tool == "dnf" else None,
        ):
            command = build_uninstall_command(
                {"source": "rpm", "package_id": "firefox"},
                ["thunderbird", "bad;rm -rf /"],
            )
        self.assertEqual(command, "sudo dnf remove firefox thunderbird")
        self.assertEqual(
            build_uninstall_command(
                {"source": "rpm", "package_id": "firefox; rm -rf /"}
            ),
            "",
        )

    def test_flatpak_command_uses_installation(self):
        command = build_uninstall_command(
            {
                "source": "flatpak",
                "package_id": "org.mozilla.firefox",
                "installation": "user",
            }
        )
        self.assertEqual(command, "flatpak uninstall --user org.mozilla.firefox")

    def test_deb_pacman_snap_commands(self):
        with patch(
            "backend.package_managers.apt_dpkg.shutil.which",
            side_effect=lambda tool: "/usr/bin/apt" if tool == "apt" else None,
        ):
            deb = build_uninstall_command({"source": "deb", "package_id": "firefox"})
        self.assertEqual(deb, "sudo apt remove firefox")
        self.assertEqual(
            build_uninstall_command({"source": "pacman", "package_id": "firefox"}),
            "sudo pacman -R firefox",
        )
        self.assertEqual(
            build_uninstall_command({"source": "snap", "package_id": "firefox"}),
            "sudo snap remove firefox",
        )
        self.assertEqual(
            build_uninstall_command({"source": "local", "package_id": "firefox"}),
            "",
        )


class BatchUninstallTests(unittest.TestCase):
    def test_groups_by_manager_dedups_and_splits_flatpak_scopes(self):
        apps = [
            {"id": "rpm:firefox.desktop", "name": "Firefox", "source": "rpm", "package_id": "firefox"},
            {"id": "rpm:firefox-esr.desktop", "name": "Firefox ESR", "source": "rpm", "package_id": "firefox"},
            {"id": "rpm:thunderbird.desktop", "name": "Thunderbird", "source": "rpm", "package_id": "thunderbird"},
            {
                "id": "flatpak:org.foo.A",
                "name": "Foo",
                "source": "flatpak",
                "package_id": "org.foo.A",
                "installation": "system",
            },
            {
                "id": "flatpak:org.bar.B",
                "name": "Bar",
                "source": "flatpak",
                "package_id": "org.bar.B",
                "installation": "user",
            },
            {"id": "snap:code", "name": "Code", "source": "snap", "package_id": "code"},
            {"id": "local:mine.desktop", "name": "Mine", "source": "local", "package_id": "mine"},
            {"id": "rpm:bad.desktop", "name": "Bad", "source": "rpm", "package_id": "bad; rm -rf /"},
        ]
        with patch(
            "backend.package_managers.rpm_dnf.shutil.which",
            side_effect=lambda tool: "/usr/bin/dnf" if tool == "dnf" else None,
        ):
            preview = build_batch_uninstall(apps)

        self.assertEqual(preview["commandCount"], 4)
        self.assertEqual(
            [group["label"] for group in preview["groups"]],
            ["RPM", "Flatpak (system)", "Flatpak (user)", "Snap"],
        )
        self.assertEqual(
            preview["command"],
            "\n".join([
                "sudo dnf remove firefox thunderbird",
                "flatpak uninstall --system org.foo.A",
                "flatpak uninstall --user org.bar.B",
                "sudo snap remove code",
            ]),
        )
        self.assertEqual(preview["selectedCount"], 8)
        skipped_names = {item["name"] for item in preview["skipped"]}
        self.assertEqual(skipped_names, {"Mine", "Bad"})
        reasons = {item["name"]: item["reason"] for item in preview["skipped"]}
        self.assertIn("package manager", reasons["Mine"])
        self.assertIn("validation", reasons["Bad"])

    def test_deb_pacman_and_appimage_lines_are_quoted(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = make_appimage(Path(tmp) / "My App.AppImage")
            key = str(image.resolve())
            apps = [
                {"id": "deb:firefox", "name": "Firefox", "source": "deb", "package_id": "firefox"},
                {"id": "pacman:vlc", "name": "VLC", "source": "pacman", "package_id": "vlc"},
                {"id": "appimage:x", "name": "My App", "source": "appimage", "package_id": key},
            ]
            with patch(
                "backend.package_managers.apt_dpkg.shutil.which",
                side_effect=lambda tool: "/usr/bin/apt" if tool == "apt" else None,
            ):
                with patch(
                    "backend.package_managers.appimage.shutil.which",
                    return_value="/usr/bin/gio",
                ):
                    preview = build_batch_uninstall(apps)

        self.assertEqual(
            preview["command"],
            "\n".join([
                "sudo apt remove firefox",
                "sudo pacman -R vlc",
                f"gio trash -- {shlex.quote(key)}",
            ]),
        )
        self.assertEqual(preview["skipped"], [])

    def test_all_local_entries_produce_no_command(self):
        preview = build_batch_uninstall([
            {"id": "local:a.desktop", "name": "A", "source": "local", "package_id": "a"},
        ])
        self.assertEqual(preview["command"], "")
        self.assertEqual(preview["groups"], [])
        self.assertEqual(len(preview["skipped"]), 1)
        self.assertEqual(preview["skipped"][0]["reason"], "Not managed by a package manager")

    def test_unavailable_command_tool_marks_app_skipped(self):
        with patch("backend.package_managers.apt_dpkg.shutil.which", return_value=None):
            preview = build_batch_uninstall([
                {"id": "deb:firefox", "name": "Firefox", "source": "deb", "package_id": "firefox"},
            ])
        self.assertEqual(preview["command"], "")
        self.assertEqual(preview["skipped"][0]["reason"], "No removal command available")

    def test_appimage_that_disappears_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = make_appimage(Path(tmp) / "Gone.AppImage")
            key = str(image.resolve())
            image.unlink()
            preview = build_batch_uninstall([
                {"id": "appimage:x", "name": "Gone", "source": "appimage", "package_id": key},
            ])
        self.assertEqual(preview["command"], "")
        self.assertEqual(preview["skipped"][0]["reason"], "Identifier failed validation")


class ModelSelectionTests(unittest.TestCase):
    @staticmethod
    def _make_model(apps):
        from PySide6.QtCore import QObject, Signal
        from backend.model import ApplicationModel

        class FakeDetectionManager(QObject):
            detectionStarted = Signal()
            detectionFinished = Signal(list, list)
            detectionError = Signal(str)

            def __init__(self, parent=None):
                super().__init__(parent)

            def start_detection(self):
                self.detectionStarted.emit()

        with patch("backend.model.DetectionManager", FakeDetectionManager):
            model = ApplicationModel()
        model._on_detection_finished(apps, ["all", "rpm", "deb", "local"])
        return model

    def setUp(self):
        self.apps = [
            {"id": "rpm:a", "name": "Alpha", "source": "rpm", "source_label": "RPM", "package_id": "a"},
            {"id": "deb:c", "name": "Gamma", "source": "deb", "source_label": "APT/DEB", "package_id": "c"},
            {"id": "rpm:b", "name": "Beta", "source": "rpm", "source_label": "RPM", "package_id": "b"},
            {"id": "local:d", "name": "Delta", "source": "local", "source_label": "Local", "package_id": "d"},
        ]
        self.model = self._make_model(self.apps)

    def test_selection_survives_filter_and_select_all_visible(self):
        model = self.model
        self.assertFalse(model.selectionMode)
        model.enterSelectionMode()
        self.assertTrue(model.selectionMode)
        model.toggleSelectionRow(0)
        self.assertEqual(model.selectedCount, 1)
        self.assertTrue(model.data(model.index(0, 0), model.SelectedRole))

        model.searchText = "gamma"
        self.assertEqual(model.count, 1)
        self.assertEqual(model.selectedCount, 1)
        model.searchText = ""

        model.clearSelection()
        model.sourceFilter = "rpm"
        self.assertEqual(model.count, 2)
        model.selectAllVisible()
        self.assertEqual(model.selectedCount, 2)
        selected_ids = {app["id"] for app in model._all_applications if app["id"] in model._selected_ids}
        self.assertEqual(selected_ids, {"rpm:a", "rpm:b"})

        model.exitSelectionMode()
        self.assertFalse(model.selectionMode)
        self.assertEqual(model.selectedCount, 0)

    def test_refresh_prunes_removed_selected_apps_only(self):
        model = self.model
        model.enterSelectionMode()
        model.toggleSelectionRow(0)
        self.assertEqual(model.selectedCount, 1)
        remaining = [app for app in self.apps if app["id"] != "rpm:a"]
        model._on_detection_finished(remaining, ["all", "rpm", "deb", "local"])
        self.assertEqual(model.selectedCount, 0)
        self.assertTrue(model.selectionMode)

        model.toggleSelectionRow(0)
        self.assertEqual(model.selectedCount, 1)
        refreshed = remaining + [{
            "id": "rpm:new", "name": "New", "source": "rpm",
            "source_label": "RPM", "package_id": "new",
        }]
        model._on_detection_finished(refreshed, ["all", "rpm", "deb", "local"])
        self.assertEqual(model.selectedCount, 1)

    def test_batch_preview_uses_selected_apps(self):
        model = self.model
        model.enterSelectionMode()
        model.toggleSelectionRow(0)
        model.toggleSelectionRow(1)
        with patch(
            "backend.package_managers.rpm_dnf.shutil.which",
            side_effect=lambda tool: "/usr/bin/dnf" if tool == "dnf" else None,
        ):
            preview = model.batchRemovalPreview()
        self.assertEqual(preview["selectedCount"], 2)
        self.assertEqual(preview["command"], "sudo dnf remove a")
        self.assertEqual(preview["groups"][0]["label"], "RPM")


class _FakeDebManager(PackageManager):
    id = "deb"
    display_name = "APT/DEB"
    executable = "true"

    def detect_packages(self):
        return {
            "foo": {
                "name": "foo",
                "version": "1.2",
                "size": 4096,
                "summary": "Foo app",
                "arch": "amd64",
                "vendor": "",
                "install_time": 0,
                "source_package": "",
            }
        }

    def resolve_owner(self, path, entry, packages, desktop_id):
        return "foo" if path.name == "foo.desktop" else None


class DesktopDetectionTests(unittest.TestCase):
    def test_desktop_entries_resolve_to_adapter_or_local(self):
        from backend import desktop

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, display in (("foo.desktop", "Foo"), ("mine.desktop", "Mine")):
                (root / name).write_text(
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    f"Name={display}\n"
                    f"Exec=/usr/bin/{display.lower()}\n",
                    encoding="utf-8",
                )
            with patch.object(desktop, "_application_directories", return_value=[root]):
                with patch.object(desktop, "available_managers", return_value=[_FakeDebManager()]):
                    apps = desktop.detect_desktop_applications()

        by_name = {app["name"]: app for app in apps}
        self.assertEqual(by_name["Foo"]["source"], "deb")
        self.assertEqual(by_name["Foo"]["source_label"], "APT/DEB")
        self.assertEqual(by_name["Foo"]["version"], "1.2")
        self.assertEqual(by_name["Foo"]["summary"], "Foo app")
        self.assertEqual(by_name["Mine"]["source"], "local")
        self.assertEqual(by_name["Mine"]["source_label"], "Local")
        self.assertEqual(by_name["Mine"]["package_id"], "mine")

    def test_desktop_parser_handles_comments_localized_keys_and_duplicates(self):
        from backend import desktop

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.desktop"
            good.write_text(
                "# comment\n"
                "[Other]\n"
                "Ignored=1\n"
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=First\n"
                "Name=Final\n"
                "Name[de]=Lokalisiert\n"
                "Comment=Line one\n"
                " continued\n"
                "NoDisplay=false\n",
                encoding="utf-8",
            )
            hidden = root / "hidden.desktop"
            hidden.write_text(
                "[Desktop Entry]\nType=Application\nName=Hidden\nNoDisplay=true\n",
                encoding="utf-8",
            )
            broken = root / "broken.desktop"
            broken.write_text("Name=NoSection\n", encoding="utf-8")

            entry = desktop._parse_desktop_file(good)
            self.assertEqual(entry["Name"], "Final")
            self.assertNotIn("Name[de]", entry)
            self.assertEqual(entry["Comment"], "Line one\ncontinued")
            self.assertIsNone(desktop._parse_desktop_file(hidden))
            self.assertIsNone(desktop._parse_desktop_file(broken))

    def test_stale_appimage_desktop_entry_is_skipped(self):
        from backend import desktop
        from backend.package_managers.appimage import _is_stale_appimage_desktop, _is_appimage_file

        # Create a valid AppImage header for testing
        APPIMAGE_HEADER = b"\x7fELF\x02\x01\x01\x00AI\x02" + b"\x00" * 32
        def make_appimage(path: Path, valid=True):
            path.parent.mkdir(parents=True, exist_ok=True)
            header = APPIMAGE_HEADER if valid else b"\x7fELF\x02\x01\x01\x00NO\x02" + b"\x00" * 32
            path.write_bytes(header + b"payload")
            path.chmod(0o755)
            return path

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Create a valid AppImage file
            image = make_appimage(tmp_path / "MyApp.AppImage")
            # Desktop entry pointing to existing AppImage - should NOT be stale
            entry_valid = {
                "Type": "Application",
                "Name": "MyApp",
                "Exec": f'"{image}" %U',
            }
            self.assertFalse(_is_stale_appimage_desktop(entry_valid))

            # Delete the AppImage file
            image.unlink()
            # Same desktop entry now points to deleted file - SHOULD be stale
            self.assertTrue(_is_stale_appimage_desktop(entry_valid))

            # Desktop entry with no Exec - not stale (not an AppImage entry)
            entry_no_exec = {"Type": "Application", "Name": "Test"}
            self.assertFalse(_is_stale_appimage_desktop(entry_no_exec))

            # Desktop entry pointing to non-AppImage file - not stale (not an AppImage)
            entry_other = {"Type": "Application", "Name": "Other", "Exec": "/usr/bin/ls"}
            self.assertFalse(_is_stale_appimage_desktop(entry_other))

            # Test full detection skips stale AppImage desktop entries
            root = tmp_path / "applications"
            root.mkdir()
            stale_desktop = root / "stale.desktop"
            stale_desktop.write_text(
                "[Desktop Entry]\nType=Application\nName=StaleApp\nExec=/deleted/path.AppImage\n",
                encoding="utf-8",
            )
            with patch.object(desktop, "_application_directories", return_value=[root]):
                with patch.object(desktop, "available_managers", return_value=[]):
                    apps = desktop.detect_desktop_applications()
            self.assertEqual(len(apps), 0, "Stale AppImage desktop entry should be skipped")

    def test_cleanup_stale_appimages_preview(self):
        from backend import desktop
        from backend.uninstall import build_cleanup_stale_appimages

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Create a valid AppImage file
            image = make_appimage(tmp_path / "MyApp.AppImage")
            
            # Create a desktop entry pointing to existing AppImage
            root = tmp_path / "applications"
            root.mkdir()
            valid_desktop = root / "valid.desktop"
            valid_desktop.write_text(
                f"[Desktop Entry]\nType=Application\nName=ValidApp\nExec=\"{image}\" %U\n",
                encoding="utf-8",
            )
            
            # Create a desktop entry pointing to deleted AppImage
            stale_desktop = root / "stale.desktop"
            stale_desktop.write_text(
                "[Desktop Entry]\nType=Application\nName=StaleApp\nExec=/deleted/path.AppImage\n",
                encoding="utf-8",
            )

            with patch.object(desktop, "_application_directories", return_value=[root]):
                preview = build_cleanup_stale_appimages()

            self.assertEqual(preview["selectedCount"], 1)
            self.assertEqual(preview["commandCount"], 1)
            self.assertEqual(len(preview["selected"]), 1)
            self.assertEqual(preview["selected"][0]["name"], "StaleApp")
            self.assertIn("gio trash", preview["command"])  # or rm


if __name__ == "__main__":
    unittest.main()
