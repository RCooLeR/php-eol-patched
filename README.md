# php-eol-patched

[![Build and test](https://github.com/RCooLeR/php-eol-patched/actions/workflows/test.yaml/badge.svg?branch=minimal&event=push)](https://github.com/RCooLeR/php-eol-patched/actions/workflows/test.yaml?query=branch%3Aminimal)

> ⭐ **Help make the web a bit safer.** Please [star this repository](https://github.com/RCooLeR/php-eol-patched) to help more developers discover these temporary security patches while they upgrade their apps.

PHP CLI/FPM images with selected published security backports for PHP 5.6–8.1.

The badge tracks builds and tests for all eight PHP releases on native amd64 and arm64 runners on pushes to `minimal`. Images are published by the `main` workflow after each release's checks pass.

> [!CAUTION]
> **Temporary migration aid**
>
> **These PHP versions are unsupported. Upgrade your application to a [supported official PHP release](https://www.php.net/supported-versions.php) as soon as possible.**
>
> These patches are not continued PHP support or a guarantee of security. The images also depend on old system libraries. No application compatibility or production-safety guarantee is provided.

This is an independent project, not an official PHP distribution. [PATCHES.md](PATCHES.md) lists which reviewed CVEs are fixed, not fixed or not applicable to each PHP build, with published sources and remaining limits. Two critical entries are EOL mitigations with different failure behavior from modern PHP. This is selected CVE coverage, not a complete inventory of every published PHP vulnerability.

## Images

This is the `minimal` branch. It builds only no-shell PHP CLI/FPM images. Use the [`debian` branch](https://github.com/RCooLeR/php-eol-patched/tree/debian) for a shell, apt and extension build tools, or [`main`](https://github.com/RCooLeR/php-eol-patched/tree/main) for both variants.

```sh
git clone --branch minimal --single-branch https://github.com/RCooLeR/php-eol-patched.git
cd php-eol-patched
docker buildx bake --load php71
```

| Target | Local image |
| --- | --- |
| `php56` | `php-eol-patched:5.6.40` |
| `php70` | `php-eol-patched:7.0.33` |
| `php71` | `php-eol-patched:7.1.33` |
| `php72` | `php-eol-patched:7.2.34` |
| `php73` | `php-eol-patched:7.3.33` |
| `php74` | `php-eol-patched:7.4.33` |
| `php80` | `php-eol-patched:8.0.30` |
| `php81` | `php-eol-patched:8.1.34` |

The `default`, `minimal` and `all` Bake groups each build these eight images. A plain `docker build` also produces a minimal runtime. Linux amd64 and arm64 are supported. Builds start from pinned multi-platform official PHP images, apply the patches once per architecture, and compile the selected modules. After a release's tests pass on both architectures on a push to `main`, CI publishes its multi-platform images to `ghcr.io/rcooler/php-eol-patched`. Release tags match the local tags above. Each build also gets `<tag>-<full-commit>-<run-id>-<attempt>` tags, so reruns have separate references. Tags can be reassigned; pin the multi-platform manifest digest to retain architecture selection:

```sh
docker pull ghcr.io/rcooler/php-eol-patched:7.1.33
docker image inspect --format '{{index .RepoDigests 0}}' ghcr.io/rcooler/php-eol-patched:7.1.33
```

The matching source export is published first as `<release>-source-<full-commit>-<run-id>-<attempt>`. Use the same build suffix as the runtime when obtaining its source. `<release>-source` follows the current release. Each PHP version publishes independently.

On pushes to `main`, CI checks the configuration digest and layer count of each `-amd64` and `-arm64` upload against the local image. Once both jobs pass, CI verifies that the source, minimal and Debian manifests reference the expected image digests for both platforms. Only the current `main` commit can update release tags. CI reads each tag back from GHCR and checks its digest against the run-specific manifest.

If an upload or verification fails, CI retries that operation after 15, 30, 60 and 120 seconds. If the retries run out, use **Re-run all jobs** in GitHub Actions. Both architectures must come from the same run attempt.

For maintainers: [GHCR creates new packages as private](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#pushing-container-images), even for a public repository. After the first publication, set the package visibility to **Public** in its GitHub package settings and verify an anonymous pull. Until then, pulls require package access. Pull requests, other branches and manual test runs do not publish images.

The final images start from `scratch` and contain PHP CLI/FPM, required shared libraries, CA certificates, configuration and license notices. They have no shell, package manager, compiler, PECL or extension helpers. The Debian images on the other branch use the same PHP patches and extension profile for each release; choosing a branch selects the runtime packaging, not a separate patch level.

Develop shared fixes on `main`, then port them to both variant branches while retaining each branch's build defaults, CI and documentation. Image names remain the same across branches.

All targets use the shared Dockerfile. They include OpenSSL, Phar, session, SOAP and mysqlnd, plus mysqli and PDO MySQL. PostgreSQL is available through pgsql and PDO PostgreSQL, linked to source-built libpq 16.15. Application extensions such as GD, intl, curl, ZIP, bcmath, mbstring, XML, OPcache and the pinned PECL packages are enabled in every image. [EXTENSIONS.md](EXTENSIONS.md) gives the complete per-version map.

The optional extension installation sections are clearly marked after the core build. They are enabled by default. Removing a shared extension's section may require adjusting extensions that depend on it. Extensions already built into the patched core remain enabled, including mbstring, EXIF and zlib on PHP 8.1. Optional extensions and linked system libraries need their own security maintenance; the patch table describes only the included PHP fixes.

Composer, Node.js, mail tools and database servers are not included. The minimal runtime also excludes shells, package managers and compilers. Test-only modules and tools remain in the test stage. See [CUSTOMIZING.md](CUSTOMIZING.md) for build-stage extension installation, application configuration and UID settings.

## Build and run

Use Docker with Buildx from the repository root:

```sh
docker buildx bake --load php71
docker run --rm php-eol-patched:7.1.33 php -v
```

Replace `php71` with another target, or omit the target to build all eight. `BUILD_JOBS` controls compiler parallelism:

```sh
docker buildx bake --load --set php71.args.BUILD_JOBS=4 php71
```

Select an architecture explicitly when needed:

```sh
docker buildx bake --load --set '*.platform=linux/arm64' php71
```

Building or running that image on an amd64 host requires emulation. On an ARM64 host, use the normal commands without an amd64 override. To build both architectures, use `--set '*.platform=linux/amd64' --set '*.platform+=linux/arm64'` with a multi-platform exporter such as `--push` and your own registry tags; a classic Docker image store cannot `--load` both architectures at once. CI builds and tests them separately. Only the `main` workflow publishes images.

Build all eight minimal images with any of these equivalent commands:

```sh
docker buildx bake --load
docker buildx bake --load minimal
docker buildx bake --load all
```

FPM listens on port 9000 and runs entirely as UID/GID `33:33`, with `clear_env = yes`. Mount application files at paths matching the web server's `SCRIPT_FILENAME`. Writable cache, log and upload directories must permit the worker UID. Commands must name an executable explicitly because the image has no shell:

```sh
docker run --rm php-eol-patched:7.1.33 php -m
docker run --rm php-eol-patched:7.1.33 php --ini
```

[compose.example.yaml](compose.example.yaml) shows a single PHP 8.1 service. Set its application bind mount before use. Publish FPM only to a trusted web server; the example binds the host port to loopback. FPM is not an HTTP server.

The image uses PHP's `php.ini-production`, with UTC as the timezone and session upload progress disabled. The default memory limit is `128M` and POST limit is `8M`. Mount additional INI files under `/usr/local/etc/php/conf.d/` or replace `/usr/local/etc/php-fpm.d/www.conf` for application-specific settings. Upload progress is disabled in the patched source and cannot be restored through INI settings.

## Test

The [test documentation](tests/README.md) includes the separate resource-heavy
SQLite, Keccak, SOAP, metaphone and upload regressions, which are outside the
default CI run. The normal suite includes published regressions and ordinary
compatibility controls. See [PATCHES.md](PATCHES.md#gd-exif-string-sqlite-and-sha-3-coverage)
for the affected releases and the remaining SHA-3 input-length limitation.

The test stage contains the same PHP build plus the compiler, matching source and test-only modules. Tests use local fake servers and a disposable PostgreSQL server on an isolated Docker network. Database credentials are generated for each run; no existing database is used.

```sh
docker buildx bake --load php71
docker buildx bake --load --set php71.target=test --set php71.tags=php-eol-patched:7.1.33-test php71
docker pull "$(python3 -B -c "import sys; sys.path.insert(0, 'tests'); import postgresql; print(postgresql.DEFAULT_IMAGE)")"
python3 tests/run.py --image php-eol-patched:7.1.33 --test-image php-eol-patched:7.1.33-test --version 7.1.33
```

See [tests/README.md](tests/README.md) for the selected regressions and resource limits. Passing them does not establish coverage of every vulnerability or application. Before replacing an application's image, run its own test suite and check its normal requests, jobs and integrations in staging.

## Source and modified builds

Export the complete patched PHP source, PECL and libpq source archives, and build inputs:

```sh
docker buildx bake --allow fs.write=/tmp/php-eol-source \
  --set php81.target=source --set php81.output=type=local,dest=/tmp/php-eol-source php81
mkdir -p /tmp/php-eol-modified
tar -xJf /tmp/php-eol-source/php-8.1.34-patched.tar.xz -C /tmp/php-eol-modified
```

The export's `build/` directory contains the Dockerfile, scripts, configuration, patches, licenses and this documentation. To rebuild after editing the exported source, including libmbfl:

```sh
cd /tmp/php-eol-source/build
docker buildx bake --load php81 \
  --allow fs.read=/tmp/php-eol-modified \
  --set php81.args.SOURCE_STAGE=supplied-source \
  --set php81.contexts.php-source=/tmp/php-eol-modified \
  --set php81.tags=php-eol-patched:8.1.34-modified
```

This explicit mode builds the supplied source instead of applying the repository's patch series. Its contents and behavior are the responsibility of the person changing it; retest the resulting image. Use the corresponding target and archive name for another PHP version.

Runtime images contain module lists, configure arguments, source and patch checksums, and linked package versions under `/usr/share/php-eol-patched/`. They retain system-library copyright files and full common-license texts. System-library source obligations are separate from the PHP source export.

## License

Original project files use the [MIT license](LICENSE). PHP, upstream patches, tests and libraries retain their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [LICENSES/](LICENSES/), including the LGPL terms for libmbfl. Preserve the notices and required corresponding source when redistributing binaries.
