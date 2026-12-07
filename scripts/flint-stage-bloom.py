"""Stage a versioned, checksum-verified JAR without touching the live startup JAR."""
import hashlib
import os
import re
import tempfile

import paramiko

tag = os.environ["BUILD_TAG"]
if not re.fullmatch(r"flint-26\.3-[0-9a-f]{40}", tag):
    raise ValueError("Unexpected build tag")

local = "dist/flint-26.3.jar"
expected = hashlib.file_digest(open(local, "rb"), "sha256").hexdigest()
host = os.environ["BLOOM_HOST"]
port = int(os.environ.get("BLOOM_PORT") or "2022")
directory = "flint-updates"
target = f"{directory}/{tag}.jar"
temporary = target + ".part"

with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as known_hosts:
    known_hosts.write(os.environ["BLOOM_HOST_KEY"].strip() + "\n")
    known_hosts.flush()
    with paramiko.SSHClient() as client:
        client.load_host_keys(known_hosts.name)
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        client.connect(host, port=port, username=os.environ["BLOOM_USER"],
                       password=os.environ["BLOOM_PASSWORD"], allow_agent=False,
                       look_for_keys=False, timeout=30, banner_timeout=30, auth_timeout=30)
        with client.open_sftp() as sftp:
            try:
                sftp.stat(directory)
            except FileNotFoundError:
                sftp.mkdir(directory)
            def digest(path):
                with sftp.open(path, "rb") as source:
                    return hashlib.file_digest(source, "sha256").hexdigest()
            try:
                existing = digest(target)
            except FileNotFoundError:
                existing = None
            if existing is not None:
                if existing != expected:
                    raise RuntimeError("Existing candidate differs; refusing overwrite")
            else:
                sftp.put(local, temporary, confirm=True)
                if digest(temporary) != expected:
                    sftp.remove(temporary)
                    raise RuntimeError("Remote checksum mismatch")
                sftp.rename(temporary, target)
            print(f"Verified candidate staged: {target}")
