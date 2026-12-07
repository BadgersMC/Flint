"""Stage a verified release via DuckPanel's Pterodactyl client API.

Never restart the server or overwrite its existing JAR.
Optional activation selects the candidate for the next normal restart.
"""
import hashlib
import os
import re
import sys
import time
import uuid
from urllib.parse import urlparse

import requests

tag = os.environ["BUILD_TAG"]
if not re.fullmatch(r"flint-26\.3-[0-9a-f]{40}", tag):
    raise ValueError("Unexpected build tag")
panel = os.environ["BLOOM_PANEL_URL"].rstrip("/")
server = os.environ["BLOOM_SERVER_ID"]
if urlparse(panel).scheme != "https" or not re.fullmatch(r"[a-f0-9-]{8,36}", server):
    raise ValueError("Invalid HTTPS panel address or server ID")
base = f"{panel}/api/client/servers/{server}"
headers = {
    "Authorization": "Bearer " + os.environ["BLOOM_API_KEY"],
    "Accept": "application/vnd.pterodactyl.v1+json",
}
target = f"{tag}.jar"
temporary = f"{tag}-{uuid.uuid4().hex}.part"
local = "dist/flint-26.3.jar"

def api(method, path, **kwargs):
    response = requests.request(method, base + path, headers=headers,
                                timeout=45, allow_redirects=False, **kwargs)
    if not 200 <= response.status_code < 300:
        raise RuntimeError(f"Panel {method} {path}: HTTP {response.status_code}")
    return response

def files():
    return {item["attributes"]["name"]: item["attributes"]
            for item in api("GET", "/files/list", params={"directory": "/"}).json()["data"]}

def signed_url(endpoint, **params):
    url = api("GET", endpoint, params=params).json()["attributes"]["url"]
    if urlparse(url).scheme != "https":
        raise RuntimeError("Panel returned non-HTTPS signed URL")
    return url

def remote_digest(name):
    url = signed_url("/files/download", file="/" + name)
    with requests.get(url, stream=True, timeout=90, allow_redirects=False) as response:
        if response.status_code != 200:
            raise RuntimeError(f"Download verification: HTTP {response.status_code}")
        digest = hashlib.sha256()
        for chunk in response.iter_content(1024 * 1024):
            digest.update(chunk)
        return digest.hexdigest()

def startup():
    data = api("GET", "/startup").json()
    variables = [item["attributes"] for item in data["data"]]
    matches = [v for v in variables if v["env_variable"] == "SERVER_JARFILE"]
    if len(matches) != 1 or not matches[0]["is_editable"]:
        raise RuntimeError("Editable SERVER_JARFILE startup variable not found")
    return matches[0]["server_value"]

def main():
    with open(local, "rb") as source:
        expected = hashlib.file_digest(source, "sha256").hexdigest()
    present = files()
    if target in present:
        if remote_digest(target) != expected:
            raise RuntimeError("Existing candidate differs; refusing overwrite")
    else:
        upload = signed_url("/files/upload")
        with open(local, "rb") as source:
            response = requests.post(upload, params={"directory": "/"},
                                     files={"files": (temporary, source, "application/java-archive")},
                                     timeout=300, allow_redirects=False)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f"Upload: HTTP {response.status_code}")
        if remote_digest(temporary) != expected:
            raise RuntimeError("Uploaded candidate checksum mismatch")
        if target in files():
            raise RuntimeError("Candidate appeared concurrently; refusing overwrite")
        api("PUT", "/files/rename", json={"root": "/", "files": [
            {"from": temporary, "to": target}]})
        if remote_digest(target) != expected:
            raise RuntimeError("Final remote checksum mismatch")
    print("Verified staged candidate:", target)
    if os.environ.get("BLOOM_ARM_NEXT_RESTART") != "true":
        return
    previous = startup()
    if previous == target:
        print("Candidate already selected")
        return
    approved = os.environ.get("BLOOM_EXPECTED_JAR", "")
    if not approved or (previous != approved and not
                       re.fullmatch(r"flint-26\.3-[0-9a-f]{40}\.jar", previous)):
        raise RuntimeError("Unexpected startup JAR; refusing to change it")
    if previous not in files() or not files()[previous]["is_file"]:
        raise RuntimeError("Previous startup JAR missing; rollback unavailable")
    print("Previous startup JAR (rollback):", previous)
    api("PUT", "/startup/variable", json={"key": "SERVER_JARFILE", "value": target})
    if startup() != target:
        raise RuntimeError("Startup variable verification failed; inspect DuckPanel")
    print("Selected for next normal restart; no restart initiated")

if __name__ == "__main__":
    try:
        main()
    except requests.RequestException:
        # Do not print exception URLs: signed URLs contain temporary credentials.
        sys.exit("Panel or node network request failed")
