"""Unit tests for package-manager adapters using mocked command output."""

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
from backend.uninstall import build_uninstall_command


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
        output = (
            "firefox\t100\tWeb browser\tfirefox.src.rpm\n"
            "thunderbird\t200\tMail\tfirefox.src.rpm\n"
            "firefox-libs\t300\tLibraries\tfirefox.src.rpm\n"
            "unrelated\t400\tOther\tother.src.rpm\n"
        )
        apps = [
            {"source": "rpm", "package_id": "firefox"},
            {"source": "rpm", "package_id": "thunderbird"},
        ]
        with patch("backend.package_managers.rpm_dnf.run_command", return_value=proc(output)):
            related = RpmManager().related_packages(
                {"source": "rpm", "package_id": "firefox", "source_package": "firefox.src.rpm"},
                apps,
            )
        self.assertEqual([item["name"] for item in related], ["thunderbird"])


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


if __name__ == "__main__":
    unittest.main()
