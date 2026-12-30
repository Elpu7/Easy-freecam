"""HTTP client for the Modrinth v2 release endpoints."""

import hashlib
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4


API_URL = "https://api.modrinth.com/v2"
PROJECT_ID = "CHn2cb7p"
ELIB_ID = "NTFkcp6E"
FABRIC_API_ID = "P7dR8mSH"
MOD_MENU_ID = "mOgUt4GM"
USER_AGENT = "Elpu7/Easy-freecam GitHub Actions (https://github.com/Elpu7/Easy-freecam)"


class RequestError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward an Authorization header to a redirect target.
        return None


def fetch(url, *, data=None, headers=None, label):
    try:
        request = Request(url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})})
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            return response.read()
    except HTTPError as error:
        raise RequestError(f"{label}: HTTP {error.code}", error.code) from None
    except (OSError, HTTPException):
        raise RequestError(f"{label}: network error or timeout") from None
    except ValueError:
        raise RequestError(f"{label}: invalid HTTP request") from None


def version_id(version):
    value = version.get("id")
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9]{1,32}", value):
        raise RequestError("Modrinth returned an invalid version ID")
    return value


class Modrinth:
    def __init__(self, token=None):
        self.token = token

    def json(self, path, *, label, data=None, content_type=None, authenticated=False):
        headers = {"Accept": "application/json", "Cache-Control": "no-cache"}
        if authenticated and self.token:
            headers["Authorization"] = self.token
        if content_type:
            headers["Content-Type"] = content_type
        result = fetch(API_URL + path, data=data, headers=headers, label=label)
        try:
            return json.loads(result)
        except (ValueError, UnicodeError):
            raise RequestError(f"{label}: invalid JSON response") from None

    def project_versions(self):
        return self.json(f"/project/{PROJECT_ID}/version", label="Easy Freecam Modrinth versions",
                         authenticated=True)

    def game_versions(self):
        return {entry["version"] for entry in self.json("/tag/game_version",
                                                        label="Modrinth Minecraft versions")}

    def listed_versions(self, project_id, loader, minecraft):
        query = urlencode({"loaders": json.dumps([loader]),
                           "game_versions": json.dumps([minecraft]), "include_changelog": "false"})
        versions = self.json(f"/project/{project_id}/version?{query}", label=f"{project_id} Modrinth versions")
        if not isinstance(versions, list):
            raise RequestError(f"{project_id}: invalid Modrinth version list")
        return [version for version in versions
                if version["project_id"] == project_id and version["status"] == "listed"
                and loader in version["loaders"] and minecraft in version["game_versions"]]

    def version(self, identifier):
        return self.json(f"/version/{identifier}", label="Read Modrinth version", authenticated=True)

    def version_by_hash(self, sha512):
        try:
            return self.json(f"/version_file/{sha512}?algorithm=sha512",
                             label="Modrinth JAR lookup", authenticated=True)
        except RequestError as error:
            if error.status != 404:
                raise
            return None

    def create(self, metadata, path):
        if not self.token:
            raise ValueError("MODRINTH_TOKEN is missing")
        boundary = uuid4().hex
        envelope = {**metadata, "file_parts": ["jar"], "primary_file": "jar"}
        data = b"".join([
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"data\"\r\n"
            "Content-Type: application/json\r\n\r\n".encode(),
            json.dumps(envelope).encode(),
            f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"jar\"; "
            f"filename=\"{path.name}\"\r\nContent-Type: application/java-archive\r\n\r\n".encode(),
            path.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ])
        response = self.json("/version", label="Create Modrinth version", data=data,
                             content_type=f"multipart/form-data; boundary={boundary}",
                             authenticated=True)
        if not isinstance(response, dict):
            raise RequestError("Modrinth returned an invalid create response")
        return version_id(response)

    def verify_download(self, file, sha256):
        url = file["url"]
        target = urlsplit(url)
        if target.scheme != "https" or target.netloc != "cdn.modrinth.com":
            raise RequestError("Unexpected Modrinth download host")
        actual = hashlib.sha256(fetch(url, label="Published Modrinth JAR")).hexdigest()
        if sha256 != actual:
            raise ValueError("Published Modrinth JAR differs from the validated build")
