# Motion Box icons

Keep tool icons in this folder and interface icons in the categorized `ui/` folders. PNGs with transparent backgrounds work best.

```text
icons/
  <Tool>_Default.png       # toolbox tools, for example Select_Default.png
  cursors/                 # pointer shapes
  ui/
    playback/              # play, pause, stop, first, previous, next, last, loop
    timeline/              # stretch, repeat, reverse, keyframe controls
    layers/                # layer type symbols and visibility/lock controls
    viewer/                # viewer and display mode controls
    general/               # shared interface icons
```

UI icon filenames use lowercase `snake_case`. The app searches `ui/` recursively, so the suggested subfolders are used directly. For example, save the playback icon as `ui/playback/play.png`; timeline controls such as `repeat` go in `ui/timeline/repeat.png`. State variants use `_default` and `_active` before `.png` (for example, `view_camera_active.png`). A plain filename works for both states. UI artwork is tinted by the app, so use a light monochrome shape on transparency; 32×32 source pixels are a good default.

Tool icons use the tool id or visible name and optional `_Default`, `_Hover`, `_Active` states, e.g. `Select_Active.png`. The toolbox displays these at 30×30. Tool filename matching ignores case, spaces, and separators.

The app currently draws fallbacks for several UI controls. Adding a matching PNG overrides that fallback when the control uses the icon loader. Keep existing flat files in `ui/` working while adding new icons under the category folders.
