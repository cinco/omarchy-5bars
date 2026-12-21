# Upstream

5bars needs changes **inside** Omarchy's bar engine — which layout a surface
renders, which screens get a surface at all. Those live in the middle of
`Bar.qml`, out of reach of subclassing or composition, so the engine has to be
modified. What it does **not** do is ship a modified copy.

## How it works

`Bar.qml` in this repo is a ~450-line wrapper. At startup it reads the
`Bar.qml` of the **installed** Omarchy package, applies an edit table,
compiles the result in memory, and instantiates that. The
patched text is never written to disk, so there is no staged copy for anything
else to replace. `CompiledBars.qml` (a singleton, registered by `qmldir`)
keeps each compiled text for the rest of the session, so rebuilding the bar
does not compile it again. Nothing upstream is copied into this repository — the
only upstream text here is the anchors quoted in the edit table.

Two things follow from that, and they are the whole reason for the design:

- **Upstream fixes arrive on their own.** The base is whatever version is on the
  machine, so an `omarchy update` is picked up at the next shell start.
- **An anchor that moves fails loudly and safely.** Every edit asserts its own
  match count. If one no longer matches, the plugin loads the **stock bar of
  that same version** and says why in a notification. A user never runs a
  frozen copy against a shell that has moved on.

## What the anchors do not guard

The anchor assertions cover the *patch*. They say nothing about the **host
contract** — what `configureBar` injects into a bar plugin, and what the shell
later reads back off `shell.bar`. That half has no checksum and fails
silently, which is exactly how 4.0.3 broke:

- `configureBar` stopped passing ShellRoot to a third-party bar and started
  passing `pluginShellFor(manifest)`, a `PluginShellApi` facade. The facade
  declares its own `bar` property, so the wrapper's `handOver()` — which used
  to repoint `shell.bar` at the real bar — began writing into the facade while
  the host kept reading the wrapper. Every host read degraded to a zero or an
  `"unknown"`: bar height for notification placement, `summon` of a bar-widget
  panel, `toggleBarTransparency`, `debugBarGeometry`, the panel-position
  hotkeys. The wrapper now forwards that surface explicitly.
- Third-party bar widgets stopped receiving the bar root and started receiving
  a `PluginBarApi` facade. 5bars' own Studio panel needs the real bar, so
  `injectProps` exempts `cinco.5bars` **and nothing else** — every other
  third-party widget keeps the sandbox upstream gave it.
- `pluginRegistryFor()` scopes a plugin's registry view to its own manifest,
  so the panel enumerates bar widgets from `bar.barWidgetRegistry` instead.

Pills widened that surface, so the same paragraph now covers more:

| Reached for | If it goes away |
|---|---|
| `Color.pick`, `Color.pickAlpha`, `Color.flatColor`, `Util.alpha` | checked at runtime (`pillThemingAvailable`); capsules fall back to the bar background at 0.85, which is what they were before colour was configurable |
| `~/.local/state/omarchy/current/theme/colors.toml` | read directly for the theme's full palette; absent or unreadable leaves the palette empty and tokens resolve through `Color` alone |
| `Color.backgroundChanged` / `accentChanged` | `ignoreUnknownSignals`; costs the theme-switch refresh of the palette, not the bar |
| `shell.mutateShellConfig` | already load-bearing for the panel; `healRegistry()` also uses it as a no-op write to force the host to re-hand its facades |
| a bar widget's `containmentMask` | how a capsule learns what the widget actually paints; a widget without one fills its slot, which is the old behaviour |

Checking a new release therefore means running the checker **and** confirming
`shell.qml`'s `configureBar` still hands over what the wrapper expects. The
`5bars` IPC target reports the injected shell's kind for exactly this reason:

```bash
qs ipc -i <instance> call 5bars status     # shellIsFacade tells you which
```

## Checking a new Omarchy release

The table is the single source of truth: the plugin reads it at runtime and
the offline checker reads the same file.

```bash
python3 dev/apply-edits.py /usr/share/omarchy/shell/plugins/bar/Bar.qml
```

Exits non-zero when the table does not apply, naming the first edit whose
anchor moved. Re-anchor that edit; do not hand-edit anything else.

When a supported release rewrites an anchor rather than moving it, the edit
keeps one `variants` entry per wording, each with its own `old` and `new`, and
the first one matching exactly `count` times is applied. 4.6.0 flipped the
bar's default background from opaque to clear, so `pills win over a clear
background` carries the 4.6 line and the 4.5 line, and each keeps its own
release's default. An edit with no matching variant fails like any other.

| | `edits.json` |
|---|---|
| Base | `shell/plugins/bar/Bar.qml`, read from the installed package |
| Verified against | omarchy-dev 4.0.0.r7993.g419a5a7-1; tags `v4.5.0`, `v4.5.0-rc3` (same file as r7442), `v4.5.0-rc2`; tags `v4.6.0` and `v4.6.1` (same file); omarchy-dev 4.6.0.r9521.g9623d41-1; omarchy 4.6.0.r9540.gb138f8a-1 |
| That file's sha256 (first 16) | `730e8cba2b12c3df`; `865998cec3114a39`; `ec65a435df1f82af`; `57ff2f8839d2d292`; `c6de96efd2f7f52f`; `dadbd0c47eee2905`; `2f119462e7a906ea` |
| Edits | 34 |

Until 1.2.2 a second table, `edits-legacy.json`, patched the bar before the
pool that the stable 4.0.x releases carried, and the panel kept a three-section
mode with a centre anchor and a transparency switch for it. With 4.5.0 on the
stable channel both went in 1.3.1 (1.3.0 was tagged without the code that
stopped reading it, and does not work): a 4.0.x install now gets the stock bar and
the notification, and 5bars 1.2.2 remains the release for it.

## The pooled bar (5bars 1.2.0)

r7083 rewrote the bar around a widget pool, and 29 of 35 anchors went at once.
This was a re-port rather than a re-anchor, because what the edits hook into
changed shape — and the stable channel had not moved yet, so the old table was
kept beside the new one instead of replaced:

- **Widgets come from a pool per surface.** `BarModel.layoutWidgets` gives every
  layout entry a key it keeps wherever it moves; each surface's `WidgetPool`
  builds one `WidgetHost` per key and lends it to the `ModuleSlot` showing it.
  So per-screen layouts are now per-screen *widget sets*: `screenWidgets`
  holds one `layoutWidgets` result per profile, each with its own memo,
  `BarPanel.widgets` picks the surface's, and the pool, the hosts and every
  section list read through it. Keys only need to be unique within a profile.
- **Drags write through `BarModel.moveEntry`,** which only knows
  `config.bar.layout`. `profileConfig()` hands it a config-shaped view of the
  screen's profile, and the move carries its screen, because the drag is
  cleared before the move lands.
- **The settings delta is gone.** A settings-only write keeps its widget and
  hands it the new entry, so neither the delta guard nor `pillSignature` is
  needed any more.
- **`centerAnchor` is gone,** replaced by `centerBegin`/`center`/`centerEnd`.
  Upstream's migration (1791969355) skips any config whose bar is not the
  built-in one, so 5bars splits on read and rewrites the file once
  (`migrateCenterAnchors`), profile by profile.
- **`transparent` became `background`** (`opaque`/`glassy`/`none`). Pills
  read it the way upstream does, and the pooled host calls `cycleBackground`
  where the legacy one calls `toggleTransparency`. The wrapper forwards both,
  together with `screenBarSizes`, which the pooled host now reads too.

## Drag to remove (5bars 1.2.1)

r7442 lets a widget be pulled off the bar to remove it, and routes both that
and a drop through one writer, `writeLayout(expected, edit)`. Only the drop's
anchor moved, but the removal was the bigger gap: it read the default's
sections and wrote `config.bar.layout`, so pulling a widget off a screen with
its own profile would have edited the default instead. `writeLayout` now takes
the screen and holds that screen's memo, the removal records the screen it was
pulled from, and both the drop and the removal edit the profile through
`profileConfig()`, as the drop already did.

The pooled table no longer matches r7083 (`v4.5.0-rc1`), whose drop has no
`writeLayout`. That snapshot is superseded on both channels, so it was not
given a table of its own: it falls back to the stock bar, loudly.

## The tray flag (5bars 1.2.2)

r7993 tells a widget whether it sits in the tray's drawer, with an
`inTraySection` line in the middle of `injectProps()`. One edit covered that
whole function head — the teardown guard and the line that hands 5bars' panel
the real bar — so it stopped matching and the bar fell back to stock. It is
now two edits, one per line it changes, neither spanning the new one, so the
same table matches r7993, 4.5.0 and the release candidates. The flag is derived
from the slot's own section, so nothing per-screen hangs off it.

## Placement-gated compiling (5bars 1.3.5)

Omarchy 4.6 stopped compiling every enabled bar widget. `syncPluginWidgets()`
in `shell.qml` now builds a widget's component only when `bar.layout` places
it; every other enabled widget is registered with its metadata and
`component: null`, so the editor can still list it without compiling its QML.
`placed` is `findEntryLocation()` on the `bar:` subtree, which knows nothing of
`bar.screens`. No anchor moved, so the table kept applying and the bar kept
coming up patched — with every widget that only a screen profile places
rendering 0x0.

The wrapper now fills that gap and nothing more:

- It hands the bar `screenRegistry` instead of the host's snapshot: the same
  entries, with a component filled into each slot the host left null.
- It compiles only ids that a screen profile places and the default layout
  does not, and only when the host lists them. A widget the host does not list
  is disabled, and stays unloaded. Ids in `bar.layout` stay the host's to
  compile, so a slot never swaps between two components for one widget.
- The entry point is read from the plugin's own `manifest.json`, in the
  `sourceDir` the host stamped on the metadata, and must be a relative `.qml`
  path inside it.
- 5bars' own widget, the panel button, is compiled by the wrapper wherever it
  sits (5bars 1.3.6). Its id is also the active bar's, and
  `findEntryLocation()` answers `bar-option` for it before reading the layout,
  so the host never counts it as placed. Without it the button was gone, and
  so was the panel's one-time repair of `plugins[]` markers, which runs when
  the button is built.
- `registryDead()` counts only ids in `bar.layout`, minus 5bars' own. A widget
  that sits only on a screen profile now has a null component by design, not a
  dead one.

`omarchy-shell 5bars status` lists the widgets compiled this way under
`screenWidgets`.

## Licence

Omarchy is MIT (David Heinemeier Hansson). The anchors in the edit tables quote
its source; `LICENSE` carries both notices.
