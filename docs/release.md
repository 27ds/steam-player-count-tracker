# Release

This document describes how releases are versioned, built and published.
For building and running the containers, see [Docker Setup](docker.md).

## Table of Contents

- [Release](#release)
  - [Table of Contents](#table-of-contents)
  - [Overview](#overview)
  - [Versioning](#versioning)
  - [Creating a Release](#creating-a-release)
  - [Release Workflow](#release-workflow)
  - [Published Artifacts](#published-artifacts)
    - [Docker Images](#docker-images)
    - [Release ZIP](#release-zip)
  - [Using a Release](#using-a-release)
  - [Repository Settings](#repository-settings)
  - [Troubleshooting](#troubleshooting)

---

## Overview

Releases are created manually with the GitHub Actions workflow `Release`
(`.github/workflows/Release.yml`). One release always contains backend **and** frontend
with the same version number.

Each release produces:

- a Git tag `vX.Y.Z`
- the Docker images of backend and frontend on GHCR
- a GitHub release with release notes and a ZIP archive
- a pull request that updates the `version` file on `main`

---

## Versioning

The project uses [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`):

| Bump | Example | Use for |
| :--- | :--- | :--- |
| `patch` | `0.1.0` → `0.1.1` | Bug fixes |
| `minor` | `0.1.1` → `0.2.0` | New features |
| `major` | `0.2.0` → `1.0.0` | Breaking changes |

The current version is read from the **latest `v*` tag**. The `version` file on `main`
is updated afterwards through a pull request (see [Repository Settings](#repository-settings)),
because `main` is protected and can only be changed via pull requests.

---

## Creating a Release

1. Make sure all changes for the release are merged into `main`.
2. Go to **Actions → Release → Run workflow**.
3. Select the branch `main` and the version bump (`patch`, `minor` or `major`).
4. Click **Run workflow**.
5. After the workflow has finished, review and merge the pull request
   `chore: bump version to vX.Y.Z`.

---

## Release Workflow

```mermaid
flowchart TD
    start([Run workflow]) --> version[Calculate new version from latest tag]
    version --> tests{Unit tests passed?}
    tests -- No --> abort([Abort: nothing is published])
    tests -- Yes --> build[Build runtime images]
    build --> push[Push images to GHCR]
    push --> tag[Commit version file and push tag vX.Y.Z]
    tag --> zip[Build release ZIP]
    zip --> release[Create GitHub release]
    release --> pr[Open PR to update version file on main]
```

| Step | Description |
| :--- | :--- |
| Calculate new version | Reads the latest `v*` tag and increases it according to the selected bump. |
| Run tests | Runs `make backend-unittest` and `make frontend-unittest`. If a test fails, the release is aborted before anything is published. |
| Build runtime images | Builds the `runtime` target of backend and frontend. |
| Push images to GHCR | Pushes both images with the tags `X.Y.Z` and `latest`. Done **before** tagging, so a failed push does not leave a tag behind. |
| Commit version and tag | Writes the new version into `version` on a detached commit and pushes only the tag (not `main`). |
| Build release ZIP | Packs the files needed to run the release and pins the images to the released version. |
| Create GitHub release | Creates the release with generated release notes and attaches the ZIP. |
| Open PR | Opens a pull request that updates the `version` file on `main`. |

---

## Published Artifacts

### Docker Images

| Image | Tags |
| :--- | :--- |
| `ghcr.io/27ds/steam-player-count-tracker-backend` | `X.Y.Z`, `latest` |
| `ghcr.io/27ds/steam-player-count-tracker-frontend` | `X.Y.Z`, `latest` |

- `X.Y.Z` always points to the image of this release and never changes.
- `latest` always points to the newest release.

The images are built with the label `org.opencontainers.image.source`, which links
the packages to this repository on GitHub.

### Release ZIP

The ZIP contains everything needed to run the application with the published images:

```text
steam-player-count-tracker-vX.Y.Z/
├── backend/
│   ├── docker-compose.yaml
│   └── .env.example
├── frontend/
│   └── docker-compose.yaml
├── Makefile
├── README.md
├── LICENSE
└── version
```

In the `docker-compose.yaml` files of the ZIP, `:latest` is replaced by `:X.Y.Z`.
This way an older release always starts its own images, even if newer releases exist.
In the repository the compose files keep `:latest`.

---

## Using a Release

1. Download and extract the ZIP from the [releases page](https://github.com/27ds/steam-player-count-tracker/releases).
2. Create the environment file and set the database credentials:

   ```sh
   cp backend/.env.example backend/.env
   ```

3. Start the application:

   ```sh
   make backend-up
   make frontend-up
   ```

4. Open <http://localhost:8080>.

Docker pulls the images from GHCR on the first start. No build is required.

---

## Repository Settings

The following settings are required once for the release workflow to work:

| Setting | Where | Why |
| :--- | :--- | :--- |
| Allow GitHub Actions to create and approve pull requests | Settings → Actions → General → Workflow permissions | Needed to open the version PR. |
| Package visibility: Public | Package settings → Change visibility (backend and frontend) | Lets `make backend-up` pull the images without `docker login`. |
| Actions access: Write | Package settings → Manage Actions access (backend and frontend) | Lets the workflow push new versions of the images. |

---

## Troubleshooting

| Error | Cause | Solution |
| :--- | :--- | :--- |
| `error from registry: denied` when pushing images | The package exists but the repository has no write access. Happens on the first push of a new package. | Add the repository under **Manage Actions access** with role **Write**, delete the tag of the failed run (if any) and run the workflow again. |
| `fatal: tag 'vX.Y.Z' already exists` | A previous run created the tag but failed later. | Delete the tag under **Code → Tags** and run the workflow again. |
| `GitHub Actions is not permitted to create or approve pull requests` | The repository setting is disabled. | Enable the setting (see [Repository Settings](#repository-settings)). The release itself is already complete; open the PR for the pushed branch `chore/release-vX.Y.Z` manually. |
| `not found` or `denied` when running `make backend-up` | The image version does not exist on GHCR or the package is private. | Check the image name and tag in `docker-compose.yaml` and make the packages public. |
