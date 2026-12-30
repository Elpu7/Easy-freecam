import contextlib
from copy import deepcopy
from email import policy
from email.parser import BytesParser
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

import modrinth_api
import release_modrinth as release
from validate_jars import COMMON_MIXINS, METADATA, read_properties


ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 40
QUILT_MIXINS = "easy-freecam.quilt.mixins.json"
ELIB_VERSION = "2.0.1+26.4.1"
FIXTURE_PROPERTIES = """\
archives_base_name=Easy-freecam
mod_version=3.0.2+26.4.1
minecraft_version=26.4.1
minecraft_dependency=~26.4.1
minecraft_version_range=[26.4]
loader_dependency=>=0.20.0
quilt_loader_dependency=>=0.31.0-beta.6
neoforge_version=26.4.0.0-beta
elib_version=2.0.1+26.4.1
"""


class MockServer:
    def __init__(self):
        self.versions = []
        self.maven_missing = set()
        self.posts = []
        self.requests = []
        self.fail_create = {}
        self.hide_after_create = False
        self.stale_version_list = False
        self.created_files = {}
        self.fabric_available = True
        self.elib_versions = [
            {"id": f"elib{loader}", "project_id": release.ELIB_ID, "status": "listed",
             "version_number": ELIB_VERSION, "loaders": [loader],
             "game_versions": ["26.4"] if loader == "neoforge" else ["26.4.1", "26.4.2"]}
            for loader in METADATA
        ]
        self.elib_maven_version = ELIB_VERSION
        self.corrupt_cdn = False
        self.corrupt_metadata = False

    def built_jar(self, loader):
        return next(Path(loader, "build/libs").glob("*.jar")).read_bytes()

    def maven_jar(self, loader):
        contents = io.BytesIO()
        version = self.elib_maven_version
        if loader == "neoforge":
            metadata = f'[[mods]]\nmodId="elib"\nversion="{version}"'
        else:
            mod = {"id": "elib", "version": version}
            metadata = json.dumps({"quilt_loader": mod} if loader == "quilt" else mod)
        with ZipFile(contents, "w") as archive:
            archive.writestr(METADATA[loader], metadata)
        return contents.getvalue()

    def fetch(self, url, *, data=None, headers=None, label):
        self.requests.append((url, data is not None, headers or {}))
        target = urlsplit(url)
        if target.netloc == "maven.elpu7.dev":
            artifact = target.path.split("/")[-3]
            loader = artifact.removeprefix("elib-")
            if loader in self.maven_missing:
                raise release.RequestError("Maven artifact missing", 404)
            if url.endswith(".pom"):
                return (f'<project xmlns="http://maven.apache.org/POM/4.0.0"><groupId>dev.elpu7</groupId>'
                        f'<artifactId>{artifact}</artifactId><version>{ELIB_VERSION}'
                        '</version></project>').encode()
            return self.maven_jar(loader)
        if target.netloc == "cdn.modrinth.com":
            assert "Authorization" not in (headers or {})
            return b"corrupt" if self.corrupt_cdn else self.created_files[target.path]
        assert target.netloc == "api.modrinth.com", url
        path = target.path.removeprefix("/v2")
        versions = [] if self.hide_after_create and self.posts else self.versions
        if path == "/tag/game_version":
            payload = [{"version": f"26.4{suffix}"} for suffix in ("", ".1", ".2")]
        elif path == f"/project/{release.FABRIC_API_ID}/version":
            payload = [{"project_id": release.FABRIC_API_ID, "status": "listed",
                        "game_versions": ["26.4", "26.4.1", "26.4.2"],
                        "loaders": ["fabric", "quilt"]}] if self.fabric_available else []
        elif path == f"/project/{release.ELIB_ID}/version":
            assert "Authorization" not in (headers or {})
            query = parse_qs(target.query)
            loaders = json.loads(query["loaders"][0])
            games = json.loads(query["game_versions"][0])
            assert len(loaders) == len(games) == 1
            # Return all rows to exercise the client's defensive filtering too.
            payload = self.elib_versions
        elif path == f"/project/{release.PROJECT_ID}/version":
            payload = [] if self.stale_version_list else versions
        elif path.startswith("/version_file/"):
            digest = path.rsplit("/", 1)[1]
            payload = next((version for version in versions
                            if version["files"][0]["hashes"]["sha512"] == digest), None)
            if payload is None:
                raise release.RequestError("File not found", 404)
        elif path.startswith("/version/"):
            identifier = path.rsplit("/", 1)[1]
            payload = next((version for version in versions if version["id"] == identifier), None)
            if payload is None:
                raise release.RequestError("Version not found", 404)
        elif path == "/version" and data is not None:
            assert headers["Authorization"] == "test-token"
            content_type = headers["Content-Type"]
            message = BytesParser(policy=policy.default).parsebytes(
                f"Content-Type: {content_type}\r\n\r\n".encode() + data)
            metadata, jar = list(message.iter_parts())
            expected = json.loads(metadata.get_payload(decode=True))
            assert expected.pop("file_parts") == ["jar"]
            assert expected.pop("primary_file") == "jar"
            assert metadata.get_param("name", header="content-disposition") == "data"
            assert jar.get_param("name", header="content-disposition") == "jar"
            loader, = expected["loaders"]
            self.posts.append(loader)
            error = self.fail_create.pop(loader, None)
            if error == "before":
                raise release.RequestError("Create version: network error")
            name, contents = jar.get_filename(), jar.get_payload(decode=True)
            assert self.built_jar(loader) == contents
            payload = self.add(expected, name, contents)
            if self.corrupt_metadata:
                payload["game_versions"] = ["26.4"]
            if error == "after":
                raise release.RequestError("Create version: HTTP 503", 503)
        else:
            raise AssertionError(f"Unexpected mocked request: {url}")
        return json.dumps(payload).encode()

    def add(self, metadata, name, contents):
        identifier = f"version{len(self.versions) + 1}"
        path = f"/files/{identifier}/{name}"
        self.created_files[path] = contents
        version = {**deepcopy(metadata), "id": identifier,
                   "files": [{"filename": name, "primary": True,
                              "hashes": {"sha512": hashlib.sha512(contents).hexdigest()},
                              "url": f"https://cdn.modrinth.com{path}"}]}
        self.versions.append(version)
        return version


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.work = Path(temp)
        last_cwd = Path.cwd()
        os.chdir(temp)
        self.addCleanup(os.chdir, last_cwd)
        self.server = MockServer()
        self.enterContext(patch.object(modrinth_api, "fetch", self.server.fetch))
        self.enterContext(patch.object(release, "fetch", self.server.fetch))
        self.enterContext(patch.object(release.time, "sleep"))
        Path("gradle.properties").write_text(FIXTURE_PROPERTIES)
        self.properties = read_properties()
        self.env = {
            "RELEASE_MODE": "preview", "RELEASE_FABRIC": "true", "RELEASE_QUILT": "true",
            "RELEASE_NEOFORGE": "false", "RELEASE_MINECRAFT": "26.4.1", "RELEASE_CHANNEL": "release",
            "RELEASE_CHANGELOG": "Line one\n- Line two", "GITHUB_SHA": SHA,
            "GITHUB_REPOSITORY": "Elpu7/Easy-freecam", "GITHUB_REF": "refs/heads/release/26.4.1",
            "GITHUB_EVENT_NAME": "workflow_dispatch", "MODRINTH_TOKEN": "test-token",
        }
        self.bundle = self.work / "bundle"
        for loader in METADATA:
            self.make_jar(loader)

    def make_jar(self, loader):
        target = Path(loader, "build/libs")
        target.mkdir(parents=True, exist_ok=True)
        filename = f"Easy-freecam-{self.properties['mod_version']}-{loader}.jar"
        paths = {
            "fabric": "fabric/src/main/resources/fabric.mod.json",
            "quilt": "quilt/src/main/resources/quilt.mod.json",
            "neoforge": "neoforge/src/main/resources/META-INF/neoforge.mods.toml",
        }
        metadata = (ROOT / paths[loader]).read_text()
        for key, value in {**self.properties, "version": self.properties["mod_version"]}.items():
            metadata = metadata.replace("${" + key + "}", value)
        with ZipFile(target / filename, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\nFabric-Mapping-Namespace: official\n")
            archive.writestr(METADATA[loader], metadata)
            configs = (*COMMON_MIXINS, QUILT_MIXINS) if loader == "quilt" else COMMON_MIXINS
            for index, name in enumerate(configs):
                mixin = {"package": "fixture", "required": True, "minVersion": "0.8",
                         "compatibilityLevel": "JAVA_25", "injectors": {"defaultRequire": 1},
                         "client": [f"Mixin{index}"]}
                archive.writestr(name, json.dumps(mixin))
                archive.writestr(f"fixture/{mixin['client'][0]}.class", bytes.fromhex("cafebabe"))

    def run_phase(self, phase):
        output = io.StringIO()
        errors = io.StringIO()
        args = ["release_modrinth.py", phase, "--bundle", str(self.bundle)]
        with patch.dict(os.environ, self.env, clear=True), patch("sys.argv", args), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = release.main()
        return status, output.getvalue() + errors.getvalue()

    def prepare(self):
        self.env["RELEASE_MODE"] = "publish"
        status, report = self.run_phase("prepare")
        self.assertEqual(status, 0, report)
        self.assertFalse(any(post or "Authorization" in headers for _, post, headers in self.server.requests))

    def add_release(self, loader, **changes):
        spec = release.Release.from_env(self.env, self.properties)
        target = release.Target(loader, Path(spec.filename(loader)))
        release.modrinth_dependencies(loader, spec.minecraft, self.properties,
                                      release.Modrinth(), target.dependencies)
        return self.server.add({**spec.metadata(target), **changes}, spec.filename(loader),
                               self.server.built_jar(loader))

    def test_preview_reads_public_state_without_using_token(self):
        self.env["GITHUB_REF"] = "refs/heads/master"
        status, output = self.run_phase("prepare")
        self.assertEqual(status, 0, output)
        for value in (SHA, "Easy Freecam", "26.4.1", "Line two", "Fabric API", "Mod Menu",
                      "quilt", self.properties["mod_version"], "Ready to upload",
                      "dev.elpu7:elib-fabric:" + ELIB_VERSION, "/version/elibfabric",
                      hashlib.sha256(self.server.built_jar("fabric")).hexdigest()):
            self.assertIn(value, output)
        self.assertFalse(self.bundle.exists())
        self.assertFalse(any(post or "Authorization" in headers for _, post, headers in self.server.requests))

    def test_preview_cannot_invoke_publish(self):
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("requires publish mode", output)
        self.assertEqual(self.server.requests, [])

    def test_rejects_empty_selection_and_unapproved_publish(self):
        self.env.update(RELEASE_FABRIC="false", RELEASE_QUILT="false")
        self.assertIn("Select at least one loader", self.run_phase("check")[1])
        self.env.update(RELEASE_FABRIC="true", RELEASE_MODE="publish")
        for ref in ("refs/heads/master", "refs/heads/feature", "refs/tags/release/26.4.1",
                    "refs/heads/release/26.5", "refs/heads/Release/26.4.1"):
            with self.subTest(ref=ref):
                self.env["GITHUB_REF"] = ref
                self.assertIn("approved release branch", self.run_phase("check")[1])
        self.assertEqual(self.server.requests, [])

    def test_publish_checks_branch_build_input_and_version_suffix(self):
        for minecraft in ("26.3", "26.4", "26.4.1"):
            with self.subTest(minecraft=minecraft):
                env = dict(self.env, RELEASE_MODE="publish", RELEASE_MINECRAFT=minecraft,
                           GITHUB_REF=f"refs/heads/release/{minecraft}")
                props = dict(self.properties, minecraft_version=minecraft, mod_version=f"1.0+{minecraft}")
                self.assertEqual(release.Release.from_env(env, props).minecraft, minecraft)
                for bad_env, bad_props in (
                    (dict(env, RELEASE_MINECRAFT="26.5"), props),
                    (env, dict(props, minecraft_version="26.5")),
                    (env, dict(props, mod_version="1.0+26.5")),
                ):
                    with self.assertRaisesRegex(ValueError, "Release branch requires Minecraft"):
                        release.Release.from_env(bad_env, bad_props)
                for key, value in (("GITHUB_EVENT_NAME", "push"), ("GITHUB_REPOSITORY", "fork/repo")):
                    with self.assertRaisesRegex(ValueError, "approved release branch"):
                        release.Release.from_env(dict(env, **{key: value}), props)
        self.assertEqual(self.server.requests, [])

    def test_missing_maven_blocks_all_uploads(self):
        self.prepare()
        self.server.maven_missing.add("quilt")
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("Maven artifact missing", output)
        self.assertEqual(self.server.posts, [])

    def test_wrong_maven_jar_version_blocks_publication(self):
        self.server.elib_maven_version = "2.0.1+26.4"
        status, output = self.run_phase("prepare")
        self.assertEqual(status, 1)
        self.assertIn(f"mod version: expected &#x27;{ELIB_VERSION}&#x27;", output)

    def test_missing_compatible_elib_blocks_every_selected_loader(self):
        self.prepare()
        quilt = next(entry for entry in self.server.elib_versions if entry["loaders"] == ["quilt"])
        for key, invalid in (("status", "archived"), ("version_number", "2.0.1+26.4"),
                             ("game_versions", ["26.4"]), ("loaders", ["fabric"])):
            with self.subTest(key=key):
                original = quilt[key]
                quilt[key] = invalid
                status, output = self.run_phase("publish")
                self.assertEqual(status, 1)
                self.assertIn(f"No listed Elib {ELIB_VERSION} release for quilt on Minecraft 26.4.1", output)
                self.assertEqual(self.server.posts, [])
                quilt[key] = original

    def test_dependency_id_cannot_change_after_prepare(self):
        self.prepare()
        self.server.elib_versions[0]["id"] = "replacement"
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("bundle differs", output)
        self.assertEqual(self.server.posts, [])

    def test_wrong_minecraft_range_blocks_every_selected_loader(self):
        self.env.update(RELEASE_MODE="publish", RELEASE_NEOFORGE="true")
        status, output = self.run_phase("prepare")
        self.assertEqual(status, 1)
        self.assertIn("26.4.1 is outside the JAR range [26.4]", output)
        self.assertFalse(self.bundle.exists())
        self.assertFalse(self.server.posts)

    def test_unknown_game_version_and_missing_required_dependency(self):
        self.env.update(RELEASE_MINECRAFT="26.4.99", GITHUB_REF="refs/heads/master")
        self.server.fabric_available = False
        status, output = self.run_phase("prepare")
        self.assertEqual(status, 1)
        self.assertIn("not registered on Modrinth", output)
        self.assertIn("No listed Fabric API release", output)

    def test_neoforge_uses_declared_version_and_requires_only_elib(self):
        self.env.update(RELEASE_MINECRAFT="26.4", GITHUB_REF="refs/heads/release/26.4",
                        RELEASE_FABRIC="false",
                        RELEASE_QUILT="false", RELEASE_NEOFORGE="true")
        path = Path("gradle.properties")
        path.write_text(path.read_text().replace("minecraft_version=26.4.1", "minecraft_version=26.4")
                        .replace("minecraft_dependency=~26.4.1", "minecraft_dependency=~26.4")
                        .replace(f"mod_version={self.properties['mod_version']}",
                                 f"mod_version={self.properties['mod_version'].removesuffix('.1')}"))
        self.properties = read_properties()
        next(Path("neoforge/build/libs").glob("*.jar")).unlink()
        self.make_jar("neoforge")
        self.prepare()
        status, output = self.run_phase("publish")
        self.assertEqual(status, 0, output)
        version, = self.server.versions
        self.assertEqual(version["loaders"], ["neoforge"])
        self.assertEqual(version["dependencies"], [
            {"project_id": release.ELIB_ID, "version_id": "elibneoforge", "dependency_type": "required"},
        ])
        self.assertEqual(version["game_versions"], ["26.4"])

    def test_publish_uses_separate_correct_versions_and_rerun_is_idempotent(self):
        self.prepare()
        status, output = self.run_phase("publish")
        self.assertEqual(status, 0, output)
        fabric, quilt = self.server.versions
        self.assertEqual(fabric["dependencies"], [
            {"project_id": release.FABRIC_API_ID, "dependency_type": "required"},
            {"project_id": release.ELIB_ID, "version_id": "elibfabric", "dependency_type": "required"},
            {"project_id": release.MOD_MENU_ID, "dependency_type": "optional"},
        ])
        self.assertEqual(quilt["dependencies"], [
            {"project_id": release.ELIB_ID, "version_id": "elibquilt", "dependency_type": "required"},
            {"project_id": release.MOD_MENU_ID, "dependency_type": "optional"},
        ])
        self.assertIn("Published and verified", output)
        self.assertIn("/version/version2", output)
        self.assertEqual(self.run_phase("publish")[0], 0)
        self.assertEqual(self.server.posts, ["fabric", "quilt"])

    def test_manual_changelog_is_preserved_in_preview_and_partial_rerun(self):
        manual = self.add_release("fabric", changelog="Added later in the Modrinth editor.")
        for changelog in ("", " \t\r\n"):
            with self.subTest(changelog=changelog):
                self.env["RELEASE_CHANGELOG"] = changelog
                status, output = self.run_phase("prepare")
                self.assertEqual(status, 0, output)
                self.assertIn("Already published", output)
                self.assertIn("Managed manually in Modrinth.", output)
        self.prepare()
        status, output = self.run_phase("publish")
        self.assertEqual(status, 0, output)
        self.assertIn("Already published", output)
        self.assertEqual(self.server.posts, ["quilt"])
        self.assertEqual(manual["changelog"], "Added later in the Modrinth editor.")
        self.assertEqual(self.server.versions[-1]["changelog"], "")

    def test_explicit_changelog_conflict_blocks_publish(self):
        self.prepare()
        supplied = self.env["RELEASE_CHANGELOG"]
        existing = self.add_release("quilt", changelog=supplied + " ")
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("conflicts on changelog", output)
        self.assertEqual(existing["changelog"], supplied + " ")
        self.assertEqual(self.server.posts, [])

    def test_conflict_for_later_loader_blocks_first_post(self):
        self.prepare()
        self.add_release("quilt", version_type="beta")
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("conflicts on version_type", output)
        self.assertEqual(self.server.posts, [])

    def test_wrong_jar_or_multiple_existing_versions_fail(self):
        self.env["RELEASE_CHANGELOG"] = ""
        version = self.add_release("fabric", changelog="Edited in Modrinth.")
        version["files"][0]["hashes"]["sha512"] = "different"
        self.assertIn("JAR differs", self.run_phase("prepare")[1])
        self.add_release("fabric")
        self.assertIn("Multiple existing", self.run_phase("prepare")[1])

    def test_artifact_tampering_blocks_publish(self):
        self.prepare()
        manifest_path = self.bundle / "manifest.json"
        content = json.loads(manifest_path.read_text())
        content["files"]["fabric"]["sha256"] = "different"
        manifest_path.write_text(json.dumps(content))
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("bundle differs", output)
        self.assertEqual(self.server.posts, [])

    def test_invalid_token_is_not_used_or_logged(self):
        self.prepare()
        self.server.requests.clear()
        self.env["MODRINTH_TOKEN"] = "test-token\nunexpected-content"
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("MODRINTH_TOKEN contains invalid characters", output)
        self.assertNotIn("unexpected-content", output)
        self.assertEqual(self.server.requests, [])

    def test_response_lost_after_commit_is_reconciled_without_retry(self):
        self.prepare()
        self.server.fail_create["fabric"] = "after"
        status, output = self.run_phase("publish")
        self.assertEqual(status, 0, output)
        self.assertEqual(self.server.posts, ["fabric", "quilt"])
        self.assertIn("Published and verified after API error", output)

    def test_hash_lookup_recovers_a_post_not_yet_visible_in_the_version_list(self):
        self.prepare()
        self.server.stale_version_list = True
        self.server.fail_create["fabric"] = "after"
        status, output = self.run_phase("publish")
        self.assertEqual(status, 0, output)
        self.assertEqual(self.server.posts, ["fabric", "quilt"])
        self.assertIn("Published and verified after API error", output)

    def test_partial_run_uses_existing_version_when_retried(self):
        self.prepare()
        self.server.fail_create["quilt"] = "before"
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("could not be verified", output)
        self.assertEqual(self.server.posts, ["fabric", "quilt"])
        status, output = self.run_phase("publish")
        self.assertEqual(status, 0, output)
        self.assertIn("Already published", output)
        self.assertEqual(self.server.posts, ["fabric", "quilt", "quilt"])

    def test_unobservable_post_stops_without_another_upload(self):
        self.prepare()
        self.server.fail_create["fabric"] = "after"
        self.server.hide_after_create = True
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("could not be verified", output)
        self.assertIn("Not uploaded", output)
        self.assertEqual(self.server.posts, ["fabric"])

    def test_post_publish_checks_downloaded_jar(self):
        self.prepare()
        self.server.corrupt_cdn = True
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("Published Modrinth JAR differs", output)
        self.assertEqual(self.server.posts, ["fabric"])

    def test_rerun_checks_existing_download_before_uploading_other_loaders(self):
        self.prepare()
        self.add_release("fabric")
        self.server.corrupt_cdn = True
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("Published Modrinth JAR differs", output)
        self.assertEqual(self.server.posts, [])

    def test_post_publish_checks_server_metadata(self):
        self.prepare()
        self.server.corrupt_metadata = True
        status, output = self.run_phase("publish")
        self.assertEqual(status, 1)
        self.assertIn("conflicts on game_versions", output)
        self.assertEqual(self.server.posts, ["fabric"])

    def test_metadata_version_ranges(self):
        accepts = release.allows_minecraft
        self.assertTrue(accepts("fabric", "~26.4.1", "26.4.2"))
        self.assertFalse(accepts("quilt", "~26.4.1", "26.4"))
        self.assertFalse(accepts("fabric", "~26.4.1", "26.5"))
        self.assertTrue(accepts("quilt", "=26.4.1", "26.4.1"))
        self.assertTrue(accepts("neoforge", "[26.4]", "26.4"))
        self.assertFalse(accepts("neoforge", "[26.4]", "26.4.1"))
        self.assertTrue(accepts("neoforge", "[26.4,26.5)", "26.4.2"))
        self.assertFalse(accepts("neoforge", "[26.4,26.5)", "26.5"))
        self.assertFalse(accepts("neoforge", "(26.4,)", "26.4"))
        self.assertTrue(accepts("neoforge", "(,26.4]", "26.4"))


if __name__ == "__main__":
    unittest.main()
