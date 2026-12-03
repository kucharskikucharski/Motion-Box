# Where to edit interface text

Most labels and hints are written directly beside the UI drawing code, so search for the current wording with `rg` from the repository root.

| Text area | File | Where to look |
| --- | --- | --- |
| Tool names and tooltips | `mb_core.py` | `TOOL_INFO` |
| Canvas tool options and their hints | `mb_canvas.py` | `draw_*` methods; search for `hint=` and `hover_hint` |
| Timeline labels, filters and hints | `mb_timeline.py` | timeline drawing methods; search for `hover_hint` |
| Viewer, playback and zoom hints | `mb_panels.py` | `draw_transport`; search for `hover_hint` |
| Menus and menu item labels | `mb_panels.py` | `menu_items` and `draw_menu_bar` |
| Start window and new-project form | `mb_start.py` | `draw_start_*` methods |
| Dialogs and action feedback/toasts | `mb_app.py`, `mb_panels.py` | search for `msg(` and dialog drawing methods |

Example: `rg -n "Zoom of the item" motionbox` finds the zoom hint. Change the string in place; no translation catalog is used yet.
