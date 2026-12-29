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

For a Modrinth JAR, add
`--signer-workflow Elpu7/Easy-freecam/.github/workflows/release.yml` to verify
its release workflow. Add `--source-digest <commit-sha>` to verify a specific commit.

Maintainers can run **Modrinth Release** from GitHub Actions in **preview** mode.
Select loaders that support the same Minecraft version, or run them separately.
The workflow checks the Elib version configured in `gradle.properties` in Maven
and on Modrinth for each selected loader and Minecraft version.
