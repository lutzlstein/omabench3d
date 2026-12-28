# omabench3d

UE5 GPU benchmark (T1 City Night, T2 Skyline, T3 Downpour) plus an Omarchy shell plugin (`plugin/`, id `io.github.lutzlstein.omabench3d`, CLI `plugin/bin/omabench3d-ctl`). Results: `~/.local/share/omabench3d/results`. Repo: https://github.com/lutzlstein/omabench3d

The UE project/module keep the internal name `OmaBench` (packaged launcher `Packaged/Linux/OmaBench.sh`).


![omabench3d: the OmaBench3D panel next to a windowed 1920x1080 T2 Skyline run on Omarchy](preview.png)

| Panel | Fullscreen T1 City Night (2560x1600, HUD) | Windowed T2 Skyline (1920x1080) |
|---|---|---|
| ![Panel](docs/screenshots/panel-open.png) | ![Fullscreen T1](docs/screenshots/fullscreen-t1.png) | ![Windowed T2](docs/screenshots/windowed-t2.png) |

## Install (Omarchy 4)

Needs a Vulkan GPU driver (stock Omarchy ships `vulkan-icd-loader` + the NVIDIA/AMD/Intel ICD) and `curl`, `zstd`, `jq`
(all on stock Omarchy). Fonts and the Vulkan loader are bundled; the game links only glibc/libgcc.

```bash
omarchy plugin add https://github.com/lutzlstein/omabench3d --enable   # clones the repo, validates, places the bar widget
omarchy-shell shell rescanPlugins                                      # only if the icon does not appear
```

Then click the barbell icon → **INSTALL APP**: the plugin downloads `omabench3d-linux-x86_64.tar.zst` from the
GitHub Release pinned in the plugin (`v0.5.0`), verifies it against the SHA256 hardcoded in `omabench3d-ctl` (fails closed on mismatch), and unpacks it into `~/.local/share/omabench3d/app` (~427 MB download, ~765 MB unpacked). CLI equivalent:
`~/.config/omarchy/plugins/io.github.lutzlstein.omabench3d/plugin/bin/omabench3d-ctl install-app`
(`OMABENCH3D_RELEASE_URL=file:///path/to/omabench3d-linux-x86_64.tar.zst` installs a local tarball; it must still match the pinned digest).
`appPath` defaults to `auto` (installed app, else a local `Packaged/` dev build).

New installs land in the centre of the bar (`defaultSection`). Panel settings are mirrored to `~/.local/share/omabench3d/settings.json`
and restored automatically after a remove/re-add (settings already present in `shell.json` always win).

## Remove

```bash
omarchy plugin remove io.github.lutzlstein.omabench3d   # removes the plugin and its bar entry
rm -rf ~/.local/share/omabench3d                         # optional: the downloaded app and saved results
```

Runs with your normal user permissions; it only writes under `~/.local/share/omabench3d` and its own plugin settings.

Maintainers: `tools/package.sh` builds `Packaged/`, `tools/release.sh` builds `dist/*.tar.zst` + `.sha256`,
the root `manifest.json` is the plugin's only manifest (entry points under `plugin/`).

## Tests and scoring (v0.5)

| Test | Scene | RT profile (applied at runtime per test, recorded in `tests[].rtConfig`) |
|---|---|---|
| T1 City Night | rainy noir city flythrough with parallax towers, graphic neon lightboxes, volumetric fog banks & searchlights | `hw-lumen-default`: HW Lumen GI+reflections, surface-cache lighting (`LightingMode 0`), screen traces on, max roughness 0.4, RT shadows off, translucency front-layer off |
| T2 Skyline | storm-break twilight rooftop in the City Night city: police spinner lands/lifts off, traffic, parallax curtain-wall towers, colossal stepped arcology pyramid on the horizon | `hwrt-max`: HW Lumen, hit-lighting (`r.Lumen.HardwareRayTracing.LightingMode 2`), screen traces off, max roughness 0.6, translucency front-layer reflections on, `r.RayTracing.Shadows 1` (2 spp) |
| T3 Downpour | wet neon street market under two overpasses on the City Night avenue; CC0 textured asphalt with rain-rippled puddles, street-level 60 s walk | `hw-lumen-default` (same as T1) — the load is GPU compute + translucent overdraw, not RT |

### T3 Downpour: particle pipeline

All six systems are **Niagara GPU-compute sims**, generated from code by the `OmaFx` editor commandlet
(`Source/OmaBenchEditor/Private/OmaFxCommandlet.cpp`, run by `art/build.sh`) using UE 5.9's experimental
`UNiagaraExternalEditUtilities` API, so nothing is hand-authored in the editor.

| System | What | Default load (user param) |
|---|---|---|
| `NS_Rain` | lit post-TSR velocity-aligned streaks + falling rain sheets in a 60x60x30 m box that follows the camera; killed on GPU depth-buffer collision | 400k/s spawn x 1.4 s life ≈ 500k+ live (`User.RainRate`) |
| `NS_Splash` | ground-plane droplets & impact crowns around the camera (bounce on depth buffer) | 120k/s x 0.35 s (`User.SplashRate`) |
| `NS_Drips` | awning & overpass edge drips + impact splashes | 240/s per edge (`User.DripRate`) |
| `NS_Sparks` | white-to-red cooling bursts from the failing rune sign (flicker synced to the sign's light), bounce on the street | 4k/s during bursts |
| `NS_Steam` x10 | curl-noise wispy plumes from gutter vents, leaning with wind | 600/s each (`User.SteamRate`) |
| `NS_Smoke` | layered low flat fog banks + taller haze through the market (3D noise + depth fade per pixel) | 300/s x 9 s (`User.SmokeRate`) |

Determinism: every system has determinism on, a fixed random seed (101…505 + per-component seed offset),
a fixed 1/90 s sim tick and a fixed 3 s warmup; the camera path, sign flicker and spark bursts are pure
functions of path time. Splashes are spawned on the ground plane rather than from rain collision events
(GPU sims cannot emit events), so they are statistically, not drop-for-drop, linked to the rain.
Six patrol drones (Blender `SM_Drone`) are scripted actors, not particles: paired figure-eight
patrols with banking, sweeping volumetric searchlights and blinking nav lights, all functions of time.
Meshes (overpass, stalls, vents, drone) come from `art/blender/market.py`; sign text is invented runes.

All requested UE 5.9.0 RT/Lumen CVars apply cleanly with 0 unsupported entries (`rtConfig.unsupported: []`). Native-res filmic ACES rendering is the default (`pixel = 0`); retro CRT pixelation remains opt-in via `-pixel=2|4|8` or the panel `PIXEL` option.

Per-test score = 100 x avgFps x clamp(1 - frame-time CoV, 0.8, 1), median over passes. `scores.gpu` = geometric mean of the per-test scores (T1–T3 when all three run) (`scores.tests` has each). Multi-test runs: `-tests=T1,T2,T3` runs them in order, each with its own warmup and passes; progress.json carries `test`, `testIndex`, `testCount`, and a cumulative `elapsedS/totalS`.
