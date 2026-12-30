Easy Freecam is a small client-side mod that lets you toggle a spectator-style freecam with a normal keybind instead of using commands or changing gamemodes.

It gives you a smooth free camera that can move around the world with normal movement controls.

<p align="center">
  <img alt="Fabric supported" height="56" src="https://cdn.jsdelivr.net/npm/@intergrav/devins-badges@3/assets/cozy/supported/fabric_vector.svg">
  <img alt="NeoForge supported" height="56" src="https://cdn.jsdelivr.net/npm/@intergrav/devins-badges@3/assets/cozy/supported/neoforge_vector.svg">
  <img alt="Quilt supported" height="56" src="https://cdn.jsdelivr.net/npm/@intergrav/devins-badges@3/assets/cozy/supported/quilt_vector.svg">
</p>

<p align="center">
  <a href="https://github.com/Elpu7/Easy-freecam/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/Elpu7/Easy-freecam/actions/workflows/ci.yml/badge.svg"></a>
</p>

## Features

- Smooth spectator-style freecam with a configurable keybind
- Adjustable movement, sprint, and mouse-wheel speed
- Optional hand and player model visibility
- Eat, drink, and use elytra rockets during freecam
- Blocks accidental attacks, interactions, item drops, and swaps
- Optional automatic disable when taking damage
- Client-side only
- Localization available through [Elib](https://modrinth.com/mod/elib)

## Default keybinds

- `F8` - Toggle freecam
- `Sprint key` - Toggle freecam sprint

## Requirements

### Fabric

- [Fabric API](https://modrinth.com/mod/fabric-api)
- [Elib](https://modrinth.com/mod/elib)
- [Mod Menu](https://modrinth.com/mod/modmenu)
  (optional)

### NeoForge

- [Elib](https://modrinth.com/mod/elib)

### Quilt

- [Elib](https://modrinth.com/mod/elib)
- [Mod Menu](https://modrinth.com/mod/modmenu)
  (optional)

## Verifying JAR provenance

Sign in with `gh auth login`, extract the JAR if it was downloaded in a CI
artifact ZIP, and run:

```sh
gh attestation verify path/to/Easy-freecam.jar --repo Elpu7/Easy-freecam
```

For a JAR published by the Modrinth workflow, add
`--signer-workflow Elpu7/Easy-freecam/.github/workflows/release.yml` to verify
its release workflow. Add `--source-digest <commit-sha>` to verify a specific commit.

## Branches and releases

| Branch | Minecraft | Modrinth |
| --- | --- | --- |
| `master` | Latest development target | Preview |
| `release/26.4.1` | 26.4.1 | Preview and publish |
| `release/26.4` | 26.4 | Preview and publish |
| `release/26.3` | 26.3 | Preview and publish |

Develop on `master` and port fixes to the matching release branches. CI runs
on branch pushes and pull requests. CodeQL also runs on pushes to the four
branches above. CI creates JAR attestations after a successful push to one of
these four branches in the canonical repository.

1. Run **Modrinth Release** in **preview** mode with the Minecraft version, loaders
   and changelog for the release. Preview makes public read requests.
2. On the matching release branch, select **publish** after the preview passes.
   The workflow checks the branch, Gradle version suffix and each selected JAR's
   Minecraft range. Select only loaders tested on that version. The current
   NeoForge JAR for the 26.4.1 line declares Minecraft 26.4, so use
   `release/26.4` for NeoForge 26.4 releases.
3. The publishing job verifies the validated JARs' GitHub attestations against the
   release workflow, commit and branch. Reruns verify existing releases and stop
   on conflicts.

Publish the required Elib Maven artifacts for all build modules and publish
Elib on Modrinth for the loaders selected for the Easy Freecam release. CI, CodeQL and release previews use the fixed
`elib_published_baseline` for compilation and tests. The JAR metadata still
requires `elib_version`. Local client runs and the publish build use the required
version, from the sibling Elib build or public Maven. The publish workflow checks
the Elib Maven artifact and compatible Modrinth version for each selected loader.

In GitHub, restrict the `modrinth` Environment to the three exact release-branch
names above and store `MODRINTH_TOKEN` as an environment secret. Protect
`master` and the three release branches with required CI, actionlint, dependency
review and CodeQL checks, and block force pushes and branch deletion.
