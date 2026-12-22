#!/usr/bin/env python3
"""Publish the tested PHP images and read each result back from GHCR."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from functools import partial
from typing import TypeVar

ARCHITECTURES = ("amd64", "arm64")
VARIANTS = ("-source", "", "-debian")
IMAGETOOLS = ["docker", "buildx", "imagetools"]
T = TypeVar("T")


def retry(ref: str, operation: Callable[[], T]) -> T:
    for delay in (15, 30, 60, 120):
        try:
            return operation()
        except (subprocess.CalledProcessError, ValueError) as error:
            print(f"{error}\nRetrying {ref} in {delay} seconds", file=sys.stderr, flush=True)
            time.sleep(delay)
    return operation()


def manifest(ref: str) -> tuple[str, dict]:
    raw = subprocess.check_output([*IMAGETOOLS, "inspect", "--raw", ref])
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("schemaVersion") != 2:
        raise ValueError(f"Invalid registry manifest for {ref}")
    return "sha256:" + hashlib.sha256(raw).hexdigest(), data


def stage(local: str, ref: str, arch: str) -> None:
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", local]))[0]
    if image["Os"] != "linux" or image["Architecture"] != arch:
        raise ValueError(f"Expected linux/{arch} for {local}")
    subprocess.run(["docker", "tag", local, ref], check=True)

    def upload() -> None:
        subprocess.run(["docker", "push", ref], check=True)
        digest, remote = manifest(ref)
        # Docker's image ID identifies the configuration, including the uncompressed layer digests.
        config = remote.get("config")
        layers = remote.get("layers")
        if not isinstance(config, dict) or config.get("digest") != image["Id"]:
            raise ValueError(f"Remote configuration differs from {local}")
        if not isinstance(layers, list) or len(layers) != len(image["RootFS"]["Layers"]):
            raise ValueError(f"Remote layer count differs from {local}")
        print(f"Verified {ref} at {digest}", flush=True)

    retry(ref, upload)


def assemble(repository: str, ref: str) -> str:
    children = {arch: manifest(f"{ref}-{arch}")[0] for arch in ARCHITECTURES}
    sources = [f"{repository}@{digest}" for digest in children.values()]
    subprocess.run([*IMAGETOOLS, "create", "--tag", ref, *sources], check=True)
    digest, index = manifest(ref)
    items = index.get("manifests")
    if not isinstance(items, list) or len(items) != len(children):
        raise ValueError(f"Expected one manifest per architecture for {ref}")
    try:
        actual = {(item["platform"]["os"], item["platform"]["architecture"]): item["digest"] for item in items}
    except (KeyError, TypeError) as error:
        raise ValueError(f"Invalid platform manifest for {ref}") from error
    if actual != {("linux", arch): child for arch, child in children.items()}:
        raise ValueError(f"Unexpected platforms or image digests for {ref}")
    print(f"Verified {ref} at {digest}", flush=True)
    return digest


def promote(repository: str, ref: str, digest: str) -> bool:
    # A newer push may arrive during a retry delay.
    head = subprocess.check_output(["git", "ls-remote", "--exit-code", "origin", "refs/heads/main"], text=True)
    if head.partition("\t")[0] != os.environ["GITHUB_SHA"]:
        print("Main has advanced. Skipping remaining release tags.")
        return False
    subprocess.run([*IMAGETOOLS, "create", "--tag", ref, f"{repository}@{digest}"], check=True)
    if manifest(ref)[0] != digest:
        raise ValueError(f"Release tag {ref} does not match {digest}")
    print(f"Verified {ref} at {digest}", flush=True)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("stage", "publish"))
    args = parser.parse_args()
    repository = f"ghcr.io/{os.environ['GITHUB_REPOSITORY_OWNER'].lower()}/php-eol-patched"
    build_id = "-".join(os.environ[key] for key in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
    releases = {}
    for variant in VARIANTS:
        tag = os.environ["PHP_RELEASE"] + variant
        ref = f"{repository}:{tag}-{build_id}"
        if args.phase == "stage":
            arch = os.environ["ARCH"]
            stage(f"php-eol-patched:{tag}", f"{ref}-{arch}", arch)
        else:
            releases[f"{repository}:{tag}"] = retry(ref, partial(assemble, repository, ref))

    # All three run-specific indexes must pass before any moving tag changes.
    for ref, digest in releases.items():
        if not retry(ref, partial(promote, repository, ref, digest)):
            break


if __name__ == "__main__":
    main()
