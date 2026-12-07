"""Offline tests of the staging/activation safety logic; no network calls."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

env = {
    "BUILD_TAG": "flint-26.3-" + "a" * 40,
    "BLOOM_PANEL_URL": "https://example.invalid",
    "BLOOM_SERVER_ID": "12345678",
    "BLOOM_API_KEY": "test-only",
}
with patch.dict(os.environ, env):
    spec = importlib.util.spec_from_file_location("stage", Path(__file__).with_name("flint-stage-duckpanel.py"))
    stage = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stage)

class SafetyTests(unittest.TestCase):
    def test_verified_existing_candidate_does_not_activate_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            jar = Path(directory) / "test.jar"
            jar.write_bytes(b"test jar")
            with patch.object(stage, "local", str(jar)), patch.object(stage, "files", return_value={stage.target: {"is_file": True}}), patch.object(stage, "remote_digest", return_value=stage.hashlib.sha256(b"test jar").hexdigest()), patch.object(stage, "api") as api, patch.dict(os.environ, {"BLOOM_ARM_NEXT_RESTART": "false"}):
                stage.main()
                api.assert_not_called()

    def test_mismatched_existing_candidate_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            jar = Path(directory) / "test.jar"
            jar.write_bytes(b"test jar")
            with patch.object(stage, "local", str(jar)), patch.object(stage, "files", return_value={stage.target: {"is_file": True}}), patch.object(stage, "remote_digest", return_value="wrong"), patch.object(stage, "api") as api:
                with self.assertRaisesRegex(RuntimeError, "refusing overwrite"):
                    stage.main()
                api.assert_not_called()

    def test_unexpected_startup_jar_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            jar = Path(directory) / "test.jar"
            jar.write_bytes(b"test jar")
            with patch.object(stage, "local", str(jar)), patch.object(stage, "files", return_value={stage.target: {"is_file": True}}), patch.object(stage, "remote_digest", return_value=stage.hashlib.sha256(b"test jar").hexdigest()), patch.object(stage, "startup", return_value="unexpected.jar"), patch.object(stage, "api") as api, patch.dict(os.environ, {"BLOOM_ARM_NEXT_RESTART": "true", "BLOOM_EXPECTED_JAR": "leaf.jar"}):
                with self.assertRaisesRegex(RuntimeError, "Unexpected startup JAR"):
                    stage.main()
                api.assert_not_called()

    def test_new_candidate_uploads_directly_and_verifies(self):
        with tempfile.TemporaryDirectory() as directory:
            jar = Path(directory) / "test.jar"
            jar.write_bytes(b"test jar")
            digest = stage.hashlib.sha256(b"test jar").hexdigest()
            with patch.object(stage, "local", str(jar)), patch.object(stage, "files", return_value={}), patch.object(stage, "signed_url", return_value="https://example.invalid/upload"), patch.object(stage.requests, "post") as post, patch.object(stage, "remote_digest", return_value=digest) as remote, patch.object(stage, "api") as api, patch.dict(os.environ, {"BLOOM_ARM_NEXT_RESTART": "false"}):
                post.return_value.status_code = 200
                stage.main()
                self.assertEqual(post.call_args.kwargs["files"]["files"][0], stage.target)
                remote.assert_called_once_with(stage.target)
                api.assert_not_called()

    def test_corrupt_new_candidate_is_not_activated(self):
        with tempfile.TemporaryDirectory() as directory:
            jar = Path(directory) / "test.jar"
            jar.write_bytes(b"test jar")
            with patch.object(stage, "local", str(jar)), patch.object(stage, "files", return_value={}), patch.object(stage, "signed_url", return_value="https://example.invalid/upload"), patch.object(stage.requests, "post") as post, patch.object(stage, "remote_digest", return_value="wrong"), patch.object(stage, "startup") as startup, patch.dict(os.environ, {"BLOOM_ARM_NEXT_RESTART": "true"}):
                post.return_value.status_code = 200
                with self.assertRaisesRegex(RuntimeError, "Final remote checksum mismatch"):
                    stage.main()
                startup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
