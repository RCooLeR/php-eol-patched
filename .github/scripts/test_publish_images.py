"""Exercise GHCR failure paths without contacting Docker or the registry."""

import json
import os
import subprocess
import sys
import unittest
from unittest.mock import call, patch

import publish_images as publisher


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.run_command = self.enterContext(patch.object(subprocess, "run"))
        self.output = self.enterContext(patch.object(subprocess, "check_output"))
        self.sleep = self.enterContext(patch.object(publisher.time, "sleep"))
        self.enterContext(patch("builtins.print"))
        self.enterContext(patch.dict(os.environ, GITHUB_REPOSITORY_OWNER="Owner", GITHUB_SHA="abc",
                                     GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="2", PHP_RELEASE="7.4.33", ARCH="arm64"))

    def test_retries_push_and_readback_together(self):
        local = {"Id": "config", "Os": "linux", "Architecture": "arm64", "RootFS": {"Layers": ["layer"]}}
        remote = {"schemaVersion": 2, "config": {"digest": "config"}, "layers": [{"digest": "compressed"}]}
        self.run_command.side_effect = [None, subprocess.CalledProcessError(1, "push"), None, None, None, None]
        self.output.side_effect = [
            json.dumps([local]).encode(),
            b"truncated",
            json.dumps(dict(remote, config={"digest": "stale"})).encode(),
            json.dumps(dict(remote, layers=[])).encode(),
            json.dumps(remote).encode(),
        ]
        publisher.stage("local", "tag", "arm64")
        self.assertEqual(self.sleep.call_args_list, [call(15), call(30), call(60), call(120)])
        tag = call(["docker", "tag", "local", "tag"], check=True)
        push = call(["docker", "push", "tag"], check=True)
        self.assertEqual(self.run_command.call_args_list, [tag] + [push] * 5)

    def test_wrong_local_architecture_never_uploads(self):
        self.output.return_value = b'[{"Os":"linux","Architecture":"amd64"}]'
        with self.assertRaises(ValueError):
            publisher.stage("local", "tag", "arm64")
        self.run_command.assert_not_called()
        self.sleep.assert_not_called()

    @patch.object(publisher, "manifest")
    def test_index_must_pair_each_architecture_with_its_digest(self, manifest):
        amd = {"platform": {"os": "linux", "architecture": "amd64"}, "digest": "x"}
        arm = {"platform": {"os": "linux", "architecture": "arm64"}, "digest": "y"}
        for items in ([amd], [arm, arm], [amd, arm, arm], [dict(amd, digest="y"), dict(arm, digest="x")]):
            manifest.side_effect = [("x", {}), ("y", {}), ("index", {"manifests": items})]
            with self.subTest(items=items), self.assertRaises(ValueError):
                publisher.assemble("repo", "tag")
        manifest.side_effect = [("x", {}), ("y", {}), ("index", {"manifests": [arm, amd]})]
        self.assertEqual(publisher.assemble("repo", "tag"), "index")
        self.run_command.assert_called_with(
            [*publisher.IMAGETOOLS, "create", "--tag", "tag", "repo@x", "repo@y"], check=True
        )

    @patch.object(publisher, "manifest", return_value=("stale", {}))
    def test_stale_release_rechecks_main_before_retrying(self, manifest):
        self.output.side_effect = ["abc\trefs/heads/main\n", "def\trefs/heads/main\n"]
        self.assertFalse(publisher.retry("tag", lambda: publisher.promote("repo", "tag", "index")))
        self.sleep.assert_called_once_with(15)
        self.run_command.assert_called_once_with(
            [*publisher.IMAGETOOLS, "create", "--tag", "tag", "repo@index"], check=True
        )
        manifest.assert_called_once_with("tag")

    @patch.object(sys, "argv", ["publish_images.py", "publish"])
    @patch.object(publisher, "promote")
    @patch.object(publisher, "assemble")
    def test_exhaustion_leaves_all_release_tags_untouched(self, assemble, promote):
        assemble.side_effect = ["source", "minimal"] + [ValueError("missing platform")] * 5
        with self.assertRaisesRegex(ValueError, "missing platform"):
            publisher.main()
        self.assertEqual(assemble.call_count, 7)
        self.assertEqual(self.sleep.call_count, 4)
        promote.assert_not_called()

    @patch.object(sys, "argv", ["publish_images.py", "publish"])
    @patch.object(publisher, "promote", return_value=True)
    @patch.object(publisher, "assemble", side_effect=["source", "minimal", "debian"])
    def test_source_first_and_same_attempt(self, assemble, promote):
        publisher.main()
        repo = "ghcr.io/owner/php-eol-patched"
        tags = [f"{repo}:7.4.33{variant}" for variant in ("-source", "", "-debian")]
        self.assertEqual(assemble.call_args_list, [call(repo, tag + "-abc-42-2") for tag in tags])
        self.assertEqual(promote.call_args_list, [
            call(repo, tags[0], "source"), call(repo, tags[1], "minimal"), call(repo, tags[2], "debian")
        ])
        self.sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
