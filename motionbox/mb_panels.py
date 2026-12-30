"""Motion Box - toolbox, colour picker, left (Edit) panel, right (Properties/Layers/Library) panel,
transport bar and the menu bar."""
import pygame

from mb_core import *            # noqa

SHORTCUTS = ["Space            Play / pause", "K                 Set / remove keyframe",
             "Left / Right     Previous / next frame", "W / Q            Next / previous phase",
             "V T R B P E N J H  Tools", "Shift (drag)    Axis lock / 45 deg rotation / proportional",
             "Alt + scroll      Zoom timeline", "Scroll (timeline) Up / down through layers",
             "Shift + scroll   Along the time axis", "P R T S (on timeline)  Show position / rotation / opacity / scale",
             "Ctrl+H           Replace footage", "Ctrl+R           Rename selected layers", "Arrows           Nudge selection 1 px (Shift 10) / step playhead after clicking the timeline", "[ and ]          Brush size", "Ctrl+M           Render (export video)", "U                 Show only the animated properties",
             "Shift / Ctrl + click on layers   Range / toggle single layer", "Ctrl+Z / Ctrl+Shift+Z  Undo / redo", "I / O             Work area in / out",
             "Middle drag      Pan timeline / viewport", "`  (backtick)    Fullscreen panel under cursor",
             "Ctrl+S           Save", "Ctrl+A / D / G    Select all / duplicate / group",
             "Delete           Delete selection", "Home              Fit viewport"]


def rounded_surface(surf, r):
    mask = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=r)
    out = surf.convert_alpha()
    out.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return out


class PanelsMixin:
    def popup_frame(self, rect, radius=12):
        """Use one restrained panel colour, border and soft offset shadow for popups."""
        rect = pygame.Rect(rect)
        shadow = pygame.Surface((rect.w + 14, rect.h + 14), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 24), (5, 6, rect.w + 8, rect.h + 8), border_radius=radius + 4)
        pygame.draw.rect(shadow, (0, 0, 0, 34), (7, 8, rect.w + 4, rect.h + 4), border_radius=radius + 2)
        self.screen.blit(shadow, (rect.x - 7, rect.y - 5))
        self.rrect(rect, COLOR_PANEL, radius)
        self.rrect(rect, mix(COLOR_PANEL, (116, 118, 126), 0.18), radius, 1)

    # ----------------------------------------------------------------- toolbox
    def slot_press(self, i):
        self.set_tool(self.slot_tool.get(i, SLOTS[i][0]))
        self.press_slot = (i, pygame.time.get_ticks())
        self.flyout = None

    def draw_toolbox(self):
        """One fixed column. Tools that do not fit (the timeline was dragged up) move into the arrow menu at the bottom."""
        top = self.r_tool.y
        limit = self.r_tool.bottom - 36
        y, hidden = top, []
        self.slot_pos = {}
        for i, slot in enumerate(SLOTS):
            step = 10 if slot is None else 34                      # 30 px icons, 4 px gap
            if y + step > limit:
                if slot:
                    hidden.append(slot)
                continue
            x = (self.r_tool.w - 30) // 2
            if slot is None:
                pygame.draw.line(self.screen, COLOR_LINE, (x + 3, y + 4), (x + 27, y + 4))
                y += 10
                continue
            tid = self.slot_tool.get(i, slot[0])
            rc = pygame.Rect(x, y, 30, 30)
            self.slot_pos[i] = rc
            active, hov = self.tool in slot, self.hovering(rc)
            ic, spec = load_icon_state(tid, 30, "active" if active else ("hover" if hov else "default"))
            if (active or hov) and not spec:        # idle = same colour as the background
                self.rrect(rc, COLOR_ACCENT if active else COLOR_HOVER, 8)
            ic, spec = load_icon_state(tid, 30, "active" if active else ("hover" if hov else "default"))
            if ic:                                  # your own Default / Hover / Active artwork is used as it is
                self.screen.blit(ic if (spec or active or hov) else self.idle_icon(ic), ic.get_rect(center=rc.center))
            else:
                draw_tool_icon(self.screen, tid, rc, (235, 235, 235) if (active or hov) else (178, 178, 182))
            if len(slot) > 1:                       # small rounded triangle = hold for more tools
                rpoly(self.screen, (170, 170, 170), [(rc.right - 3, rc.bottom - 7), (rc.right - 3, rc.bottom - 3), (rc.right - 7, rc.bottom - 3)], 1.1)
            if hov:
                n, k, h = TOOL_INFO[tid]
                self.hover_hint = f"{n}{' (' + k + ')' if k else ''}: {h}"
            self.hit(rc, lambda mx, my, i=i: self.slot_press(i))
            y += 34
        if hidden:
            ar = pygame.Rect((self.r_tool.w - 30) // 2, limit, 30, 24)
            self.flat_button(ar, lambda mx, my, h=hidden, a=ar: self.hidden_tools_menu(h, (a.right + 8, a.y)),
                             "More tools: there is not enough height for all of them")
            draw_icon(self.screen, "tri_d", ar, (200, 200, 205))
        # The toolbox is reserved for tools; colour controls live in the Drawing workspace.

    def hidden_tools_menu(self, hidden, pos):
        items = []
        for slot in hidden:
            for tid in slot:
                n, k, _ = TOOL_INFO[tid]
                items.append((f"{n}" + (f"  ({k})" if k else ""), (lambda tid=tid: self.set_tool(tid))))
        self.ctx = {"pos": pos, "items": items}

    def pick_flyout(self, tid):
        self.set_tool(tid)
        self.flyout = None
        self.press_slot = None
        self.flyout_rects = []

    def draw_flyout(self):
        self.flyout_rects = []
        if self.flyout is None or self.flyout not in self.slot_pos:
            return
        slot, rc = SLOTS[self.flyout], self.slot_pos[self.flyout]
        self.hit((0, 0, self.W, self.H), lambda mx, my: (setattr(self, "flyout", None), setattr(self, "press_slot", None)))
        box = pygame.Rect(rc.right + 8, rc.y, 192, len(slot) * 32 + 8)
        self.popup_frame(box)
        self.hit(box, lambda mx, my: None)
        for j, tid in enumerate(slot):
            it = pygame.Rect(box.x + 4, box.y + 4 + j * 32, 184, 32)
            if self.hovering(it):
                self.rrect(it, COLOR_HOVER, 8)
            ic = load_icon_state(tid, 30, "hover" if self.hovering(it) else "default")[0]
            ir = pygame.Rect(it.x + 2, it.y + 1, 30, 30)
            if ic:
                self.screen.blit(ic, ir)
            else:
                draw_tool_icon(self.screen, tid, ir, (235, 235, 235))
            n, k, _ = TOOL_INFO[tid]
            self.txt(n, it.x + 40, it.y + 9)
            self.txt(k, it.right - 12, it.y + 9, self.f11, COLOR_MUTED, right=True)
            self.flyout_rects.append((it, tid))
            self.hit(it, lambda mx, my, tid=tid: self.pick_flyout(tid))

    def flyout_release(self, pos):
        if self.flyout is not None:
            for rect, tid in getattr(self, "flyout_rects", []):
                if rect.collidepoint(pos):
                    self.pick_flyout(tid)
                    self.flyout = None
                    return

    # ------------------------------------------------------- colours / picker
    def color_get(self, field):
        if field == "cap":
            return (self.psel.caption_color if self.psel and self.psel.caption_color else (230, 230, 235)), 100.0
        if field == "art":
            return self.art_color, 100.0
        if field == "comp_bg":
            # [KK] zwracaj zapisany poziom przezroczystości tła kompozycji zamiast sztywnego 100.0
            d = getattr(self, "comp_dlg", None) or {}
            return tuple(d.get("color", self.art_color)), float(d.get("bg_alpha", 100.0))
        if field.startswith("lab:"):
            return tuple(self.label_list[int(field[4:])][1]), 100.0
        o = self.psel
        if o:
            return (o.fill, o.fill_a) if field == "fill" else (o.stroke, o.stroke_a)
        return (self.def_fill if field == "fill" else self.def_stroke), 100.0

    def color_set(self, field, rgb, alpha, apply=False):
        rgb = tuple(rgb)
        if field == "cap":
            for o in self.sel:
                o.caption_color = rgb
            return
        if field == "art":
            self.art_color = rgb
            return
        if field == "comp_bg":
            if self.comp_dlg:
                # [KK] zapamiętuj zarówno kolor RGB, jak i przezroczystość tła kompozycji
                self.comp_dlg["color"] = rgb
                self.comp_dlg["bg_alpha"] = float(alpha)
            return
        if field.startswith("lab:"):
            self.label_list[int(field[4:])][1] = rgb
            self.labels_sync()
            self.save_prefs()
            return
        if field == "fill":                                 # also remembered as the colour for the next shapes / fill bucket
            self.def_fill = rgb
        else:
            self.def_stroke = rgb
        for o in (self.sel if apply else []):                  # the swatches in the toolbox / palette only choose the next colour; the Fill Bucket (or Properties) paints
            if field == "fill":
                o.fill, o.fill_a, o.fill_on = rgb, alpha, True
            else:
                o.stroke, o.stroke_a, o.stroke_on = rgb, alpha, True


    def open_picker(self, field, anchor, apply=False):
        rgb, a = self.color_get(field)
        h, s, v = rgb_to_hsv(rgb)
        box = pygame.Rect(anchor[0], anchor[1], 240, 344)
        box.x = clamp(box.x, 8, self.W - 248)
        box.y = clamp(box.y, 8, self.H - 352)
        self.picker = {"field": field, "h": h, "s": s, "v": v, "a": a, "rect": box, "sv_h": None, "apply": apply}
        if not hasattr(self, "_hue_bar"):
            t = pygame.Surface((7, 1))
            for i, c in enumerate([(255, 0, 0), (255, 255, 0), (0, 255, 0), (0, 255, 255), (0, 0, 255),
                                   (255, 0, 255), (255, 0, 0)]):
                t.set_at((i, 0), c)
            self._hue_bar = rounded_surface(pygame.transform.smoothscale(t, (168, 16)), 8)

    def close_picker(self):
        self.picker, self.eyedrop = None, False

    def picker_apply(self, p=None):
        p = p or self.picker
        if not p:
            return
        self.color_set(p["field"], hsv_to_rgb(p["h"], p["s"], p["v"]), p["a"], p.get("apply", False))

    def picker_set_rgb(self, rgb, p=None):
        p = p or self.picker
        if not p:
            return
        h, s, v = rgb_to_hsv(rgb)
        if s > 0.001 and v > 0.001:
            p["h"] = h
        p["s"], p["v"] = s, v
        self.picker_apply()

    def draw_picker(self):
        p = self.picker
        if not p:
            return
        if not self.eyedrop:
            self.hit((0, 0, self.W, self.H), lambda mx, my: self.close_picker())
        b = p["rect"]
        self.rrect(b, (30, 30, 34), 16)
        self.rrect(b, (80, 80, 92), 16, 1)
        self.hit(b, lambda mx, my: None)
        x = b.x + 16
        self.txt("Custom", x, b.y + 14, self.fb2)
        cl = pygame.Rect(b.right - 40, b.y + 8, 32, 32)
        self.flat_button(cl, lambda mx, my: self.close_picker())
        pygame.draw.line(self.screen, (200, 200, 200), (cl.centerx - 5, cl.centery - 5), (cl.centerx + 5, cl.centery + 5), 2)
        pygame.draw.line(self.screen, (200, 200, 200), (cl.centerx + 5, cl.centery - 5), (cl.centerx - 5, cl.centery + 5), 2)
        self.picker_body(p, b)

    def ensure_hue_bar(self):
        if not hasattr(self, "_hue_bar"):
            t = pygame.Surface((7, 1))
            for i, c in enumerate([(255, 0, 0), (255, 255, 0), (0, 255, 0), (0, 255, 255), (0, 0, 255), (255, 0, 255), (255, 0, 0)]):
                t.set_at((i, 0), c)
            self._hue_bar = rounded_surface(pygame.transform.smoothscale(t, (168, 16)), 8)

    def picker_body(self, p, b):
        """The colour wheel area (also used permanently inside the Drawing panel)."""
        s = min(1.0, max(0.65, (b.w - 32) / 208), max(0.65, (b.h - 24) / 344))
        q = lambda value: max(1, int(round(value * s)))
        x = b.x + q(16)
        self.ensure_hue_bar()
        # saturation / value square
        sv = pygame.Rect(x, b.y + q(44), q(208), q(176))
        if p["sv_h"] != p["h"]:
            t = pygame.Surface((2, 2))
            t.set_at((0, 0), (255, 255, 255))
            t.set_at((1, 0), hsv_to_rgb(p["h"], 1, 1))
            t.set_at((0, 1), (0, 0, 0))
            t.set_at((1, 1), (0, 0, 0))
            p["sv_img"], p["sv_h"] = rounded_surface(pygame.transform.smoothscale(t, sv.size), q(12)), p["h"]
        self.screen.blit(p["sv_img"], sv.topleft)

        def sv_start(mx, my):
            def u(mx, my):
                p["s"], p["v"] = clamp((mx - sv.x) / sv.w, 0, 1), 1 - clamp((my - sv.y) / sv.h, 0, 1)
                self.picker_apply(p)
            u(mx, my)
            return u
        self.hit(sv, sv_start)
        cur = hsv_to_rgb(p["h"], p["s"], p["v"])
        mk = (int(sv.x + p["s"] * sv.w), int(sv.y + (1 - p["v"]) * sv.h))
        pygame.draw.circle(self.screen, cur, mk, q(7))
        pygame.draw.circle(self.screen, (255, 255, 255), mk, q(8), q(3))
        # eyedropper
        ey = pygame.Rect(b.x + 8, b.y + q(292), 30, 30)
        self.flat_button(ey, lambda mx, my: (setattr(self, "eyedrop", True), setattr(self, "eyedrop_p", p)), "Eyedropper: click any pixel on screen",
                         self.eyedrop)
        pipette = load_icon_state("eyedropper", 28, "default")[0]
        if pipette:
            self.screen.blit(pipette, pipette.get_rect(center=ey.center))
        else:
            pygame.draw.line(self.screen, (220, 220, 220), (ey.centerx - q(6), ey.centery + q(6)), (ey.centerx + q(3), ey.centery - q(3)), q(3))
            pygame.draw.circle(self.screen, (220, 220, 220), (ey.centerx + q(5), ey.centery - q(5)), q(4))
        # hue bar
        hb = pygame.Rect(x + q(40), b.y + q(236), q(168), q(16))
        hue_surface = self._hue_bar if self._hue_bar.get_size() == hb.size else pygame.transform.smoothscale(self._hue_bar, hb.size)
        self.screen.blit(hue_surface, hb.topleft)

        def hue_start(mx, my):
            def u(mx, my):
                p["h"] = clamp((mx - hb.x) / hb.w, 0, 0.999)
                self.picker_apply(p)
            u(mx, my)
            return u
        self.hit(hb.inflate(0, 12), hue_start)
        pygame.draw.circle(self.screen, hsv_to_rgb(p["h"], 1, 1), (int(hb.x + p["h"] * hb.w), hb.centery), q(7))
        pygame.draw.circle(self.screen, (255, 255, 255), (int(hb.x + p["h"] * hb.w), hb.centery), q(8), q(3))
        # alpha bar
        ab = pygame.Rect(x + q(40), b.y + q(264), q(168), q(16))
        if p.get("ab_key") != (cur, ab.size):
            sf = pygame.Surface(ab.size)
            for cx in range(0, ab.w, q(8)):
                for cy in range(0, ab.h, q(8)):
                    sf.fill((90, 90, 90) if (cx // q(8) + cy // q(8)) % 2 else (60, 60, 60), (cx, cy, q(8), q(8)))
            ov = pygame.Surface(ab.size, pygame.SRCALPHA)
            for cx in range(ab.w):
                pygame.draw.line(ov, (*cur, int(255 * cx / ab.w)), (cx, 0), (cx, ab.h))
            sf.blit(ov, (0, 0))
            p["ab_img"], p["ab_key"] = rounded_surface(sf, q(8)), (cur, ab.size)
        self.screen.blit(p["ab_img"], ab.topleft)

        def a_start(mx, my):
            def u(mx, my):
                p["a"] = round(clamp((mx - ab.x) / ab.w, 0, 1) * 100)
                self.picker_apply(p)
            u(mx, my)
            return u
        self.hit(ab.inflate(0, 12), a_start)
        ax = int(ab.x + p["a"] / 100 * ab.w)
        pygame.draw.circle(self.screen, (255, 255, 255), (ax, ab.centery), q(8), q(3))
        # hex + opacity
        row = b.y + q(296)
        hex_x = b.x + 52
        opacity_x = b.right - 68
        self.field((hex_x, row, opacity_x - hex_x - 4, q(32)), "#" + rgb_to_hex(cur), lambda s: self.picker_set_rgb(hex_to_rgb(s) or cur, p),
                   "pk_hex", hint="Hex colour, e.g. #1631A7")
        self.field((opacity_x, row, 48, q(32)), f"{p['a']:.0f}", lambda v: (p.__setitem__("a", clamp(v, 0, 100)), self.picker_apply(p)),
                   "pk_a", numeric=True, center=True, hint="Opacity %")
        self.txt("%", b.right - 16, row + q(9), self.f11, COLOR_MUTED)

    def draw_swatches(self, x, y):
        """Adobe-style Fill / Stroke: two overlapping squares, swap arrow, reset to defaults."""
        fill, _ = self.color_get("fill")
        stroke, _ = self.color_get("stroke")
        st, fr = pygame.Rect(x + 14, y + 14, 26, 26), pygame.Rect(x, y, 26, 26)
        self.rrect(st, stroke, 6)
        self.rrect(st, (120, 120, 120), 6, 2)
        self.rrect(fr, fill, 6)
        self.rrect(fr, (230, 230, 230), 6, 2)
        sw = pygame.Rect(x + 30, y - 4, 16, 14)
        pygame.draw.lines(self.screen, (200, 200, 200), False, [(sw.x + 1, sw.bottom - 2), (sw.x + 1, sw.y + 4), (sw.right - 4, sw.y + 4)], 2)
        rpoly(self.screen, (200, 200, 200), [(sw.right, sw.y + 4), (sw.right - 6, sw.y), (sw.right - 6, sw.y + 8)], 1)
        df = pygame.Rect(x, y + 34, 16, 16)
        self.rrect((df.x + 6, df.y + 6, 9, 9), (15, 15, 15), 2)
        self.rrect((df.x + 6, df.y + 6, 9, 9), (200, 200, 200), 2, 1)
        self.rrect((df.x, df.y, 9, 9), (235, 235, 235), 2)
        anchor = (self.r_tool.right + 8, self.r_tool.y + 8)
        for rect, hint in ((fr, "Fill colour - click to open the colour picker"), (st, "Stroke colour - click to open the colour picker"),
                           (sw, "Swap Fill and Stroke"), (df, "Default colours")):
            if self.hovering(rect):
                self.hover_hint = hint
        self.hit(st, lambda mx, my: self.open_picker("stroke", anchor))
        self.hit(fr, lambda mx, my: self.open_picker("fill", anchor))
        self.hit(sw, lambda mx, my: self.swap_colors())
        self.hit(df, lambda mx, my: self.default_colors())

    def swap_colors(self):
        f, fa = self.color_get("fill")
        s, sa = self.color_get("stroke")
        self.color_set("fill", s, sa)
        self.color_set("stroke", f, fa)

    def default_colors(self):
        self.color_set("fill", (255, 255, 255), 100.0)          # D = white fill, black stroke
        self.color_set("stroke", (0, 0, 0), 100.0)

    # -------------------------------------------------------------- left panel
    def draw_left(self):
        r = self.r_left
        self.panel(r, "left")
        self.tabs(r.x, r.y, [("Footage", 80)], self.left_tab,
                  lambda name: setattr(self, "left_tab", name))
        x, y, w = r.x + 16, r.y + 40, r.w - 32
        self.draw_footage(r, x, y, w)

    # ------------------------------------------------------------- right panel
    def draw_right(self):
        r = self.r_right
        self.panel(r, "right")
        self.tabs(r.x, r.y, [("Properties", 80), ("Library", 72)], self.right_tab,
                  lambda n: setattr(self, "right_tab", n))
        content_clip = pygame.Rect(r.x, r.y + 28, r.w, max(0, r.h - 28))
        prev = self.push_clip(content_clip)
        if self.right_tab == "Properties":                          # long panel: scroll with the wheel
            self.right_scroll = clamp(self.right_scroll, 0, self.right_max)
            self._content_end = 0
            self.hit_clip = content_clip
            try:
                self.draw_properties(pygame.Rect(r.x, r.y - int(self.right_scroll), r.w, r.h))
            finally:
                self.hit_clip = None
            self.right_max = max(0, int(self._content_end + self.right_scroll - (r.bottom - 10)))
            self.scrollbar(content_clip, content_clip.h + self.right_max, self.right_scroll)
        else:
            self.draw_library(r)
        self.pop_clip(prev)

    def toggle_paint(self, field):
        if not self.psel:
            return
        on = not getattr(self.psel, field + "_on")
        for o in self.sel:
            setattr(o, field + "_on", on)

    def reset_layer_transform(self, obj):
        """Return the selected layers to their unanimated base transform at the playhead."""
        for target in (self.sel or [obj]):
            if target.owner:
                continue
            for prop in ("x", "y", "scale", "rotation", "opacity"):
                if prop not in self.locked_props(target):
                    self.set_prop(target, prop, target.base[prop])

    def paint_section(self, x, y, w, o, field):
        on = getattr(o, field + "_on")
        self.checkbox(x, y, on, lambda mx, my: self.toggle_paint(field), f"Enable / disable {field}")
        self.txt(field.capitalize(), x + 28, y, self.fb)
        y += 28
        if not on:
            return y
        rgb, a = (o.fill, o.fill_a) if field == "fill" else (o.stroke, o.stroke_a)
        sw = pygame.Rect(x, y, 32, 32)
        self.rrect(sw, rgb, 8)
        self.rrect(sw, (200, 200, 200), 8, 1)
        self.hit(sw, lambda mx, my: self.open_picker(field, (self.r_right.x - 248, y), True))
        self.field((x + 40, y, w - 40 - 64, 32), rgb_to_hex(rgb),
                   lambda s, f=field, a=a: self.color_set(f, hex_to_rgb(s) or rgb, a, True), f"hex_{field}",
                   hint="Hex colour")
        self.field((x + w - 56, y, 40, 32), f"{a:.0f}", lambda v, f=field, rgb=rgb: self.color_set(f, rgb, clamp(v, 0, 100), True),
                   f"op_{field}", numeric=True, center=True, hint="Opacity %")
        self.txt("%", x + w - 12, y + 9, self.f11, COLOR_MUTED)
        y += 40
        if field == "stroke":
            self.button((x, y, w // 2 - 4, 32), "Center", lambda mx, my: self.msg("Stroke alignment: coming soon"))
            self.field((x + w // 2 + 4, y, w // 2 - 4, 32), f"{o.stroke_w:g}",
                       lambda v: [setattr(s, "stroke_w", clamp(v, 0.5, 200)) for s in self.sel], "stroke_w", numeric=True,
                       center=True, hint="Stroke width")
            y += 40
        return y

    def draw_properties(self, r):
        x, y, w = r.x + 16, r.y + 40, r.w - 32
        o = self.psel
        if not o:
            self.txt("No selection", x, y, self.fb)
            y += 32
            self.txt("Document", x, y, self.fb)
            y += 28
            self.txt("Artboard", x, y + 9, self.f11, COLOR_MUTED)
            sw = pygame.Rect(x + 72, y, 32, 32)
            self.rrect(sw, self.art_color, 8)
            self.rrect(sw, (200, 200, 200), 8, 1)
            self.hit(sw, lambda mx, my: self.open_picker("art", (self.r_right.x - 248, y)))
            if self.hovering(sw):
                self.hover_hint = "Artboard colour - click to open the colour picker"
            self.field((x + 112, y, w - 112, 32), rgb_to_hex(self.art_color),
                       lambda s: setattr(self, "art_color", hex_to_rgb(s) or self.art_color), "art_hex", hint="Hex colour")
            y += 40
            for label, attr, lo, hi in (("Width", "aw", 16, 16384), ("Height", "ah", 16, 16384), ("FPS", "fps", 1, 240),
                                        ("Frames", "total", 1, 10000)):
                self.txt(label, x, y + 9, self.f11, COLOR_MUTED)
                self.field((x + 72, y, w - 72, 32), getattr(self, attr),
                           lambda v, a=attr, lo=lo, hi=hi: self.set_doc(a, v, lo, hi), f"doc_{attr}",
                           numeric=True, center=True, hint=f"Document {label.lower()}")
                y += 40
            self.txt("Objects", x, y + 2, self.f11, COLOR_MUTED)
            self.txt(len(self.objs), x + w, y + 2, self.f12, COLOR_TEXT, right=True)
            y += 28
            self.button((x, y, w, 32), "+ Null Control", lambda mx, my: self.new_obj("null", self.aw // 2, self.ah // 2))
            self.button((x, y + 40, w, 32), "+ Box Object", lambda mx, my: self.new_obj("rect", self.aw // 2, self.ah // 2))
            return
        th = pygame.Rect(x, y, 112, 62)                                    # what is on the layer
        if o.kind not in ("vlayer", "rlayer") or o.kind == "rlayer" or o.items:
            self.node_thumb(o, th)
        else:
            self.rrect(th, (22, 22, 24), 6)
        pcl = self.push_clip((x + 124, y, w - 124, 62))
        self.txt(o.name if len(self.sel) == 1 else f"{len(self.sel)} objects", x + 124, y + 4, self.fb2)
        self.pop_clip(pcl)
        self.txt(f"Frame {self.frame}", x, y + 66, self.f11, COLOR_MUTED)
        y += 92
        self.divider(x, y, w)
        y += 10
        self.txt("Layer Transform", x, y, self.fb)
        reset = pygame.Rect(x + w - 52, y - 2, 52, 22)
        self.txt("Reset", reset.x, reset.y + 4, self.f11, COLOR_ACCENT_L)
        self.hit(reset, lambda mx, my, o=o: self.reset_layer_transform(o))
        y += 28
        for prop, label, factor in (("x", "X", 1), ("y", "Y", 1), ("scale", "Scale", 100),
                                    ("rotation", "Rotation", 1), ("opacity", "Opacity", 1)):
            locked = prop in self.locked_props(o)
            if locked and prop != "rotation":
                continue
            current = self.val(o, prop, self.frame) * factor
            value_text = f"{current:.1f}" if prop == "scale" else f"{current:.0f}"
            self.txt(label, x, y + 7, self.f11, COLOR_MUTED)

            def apply_value(value, prop=prop, factor=factor):
                for target in (self.sel or [o]):
                    self.set_prop(target, prop, round(float(value) / factor, 3 if prop == "scale" else 1))

            vr = self.field((x + 56, y, max(64, w - 92), 26), value_text,
                            (lambda value: None) if locked else apply_value,
                            f"prop_{id(o)}_{prop}", numeric=True, center=False,
                            hint="Driven by IK" if locked else "Click to type or drag horizontally to scrub", field_color=COLOR_FIELD)
            self.txt("%" if prop in ("scale", "opacity") else ("°" if prop == "rotation" else ""), vr.right + 4, y + 7, self.f11, COLOR_MUTED)
            if not o.owner and not locked:
                kr = pygame.Rect(x + w - 18, y + 3, 16, 20)
                here = self.frame in o.keys[prop]
                rdiamond(self.screen, kr.center, 6, COLOR_YELLOW if here else (150, 150, 150), bool(o.keys[prop]))
                self.hit(kr, lambda mx, my, prop=prop: [self.toggle_prop_key(target, prop) for target in (self.sel or [o]) if not target.owner])
            y += 32
        y += 4
        if o.kind not in ("bone", "vlayer", "rlayer", "image"):
            self.button((x, y, w // 2 - 3, 28), "Flip Horizontal", lambda mx, my: self.flip_selected("x"), radius=8, font=self.f11)
            self.button((x + w // 2 + 3, y, w // 2 - 3, 28), "Flip Vertical", lambda mx, my: self.flip_selected("y"), radius=8, font=self.f11)
            y += 36
        self.divider(x, y, w)
        y += 12
        self.button((x, y, w, 34), "Click a parent..." if self.link_mode else "Link to Parent", self.toggle_link_mode,
                    color=COLOR_ACCENT_L if self.link_mode else COLOR_BTN, radius=17, font=self.f12,
                    hint="Link: select children, press this, then click the object that should be their parent. "
                         "Children then follow the parent's movement, rotation and scale.")
        y += 44
        if o.parent:
            self.txt("Parent: " + o.parent.name, x, y + 6, self.f12)
            self.button((x + w - 64, y, 64, 24), "Unlink", lambda mx, my: self.unlink(o), radius=12)
            y += 32
        kids = [c.name for c in self.objs if c.parent is o]
        if kids:
            self.txt("Children: " + ", ".join(kids), x, y, self.f11, COLOR_MUTED)
            y += 24
        if o.ik:
            self.button((x, y, w // 2 - 4, 32), "Invert IK · Key", lambda mx, my, o=o: self.flip_ik(o), radius=8, hint="Add a stepped keyframe for the bend direction")
            self.button((x + w // 2 + 4, y, w // 2 - 4, 32), "Remove IK", lambda mx, my, o=o: self.remove_ik(o), radius=8,
                        hint="Go back to rotating the bones by hand")
            y += 44
        if self.is_joy(o) or o.kind.startswith("ctrl"):             # name shown above sliders / controllers
            self.txt("Label", x, y + 9, self.f11, COLOR_MUTED)
            self.field((x + 56, y, w - 82, 32), o.caption, lambda s, o=o: setattr(o, "caption", s), "caption",
                       hint="Text shown above this slider / controller (what it controls)")
            csw = pygame.Rect(x + w - 22, y + 7, 18, 18)
            self.rrect(csw, o.caption_color or (230, 230, 235), 9)
            self.rrect(csw, (200, 200, 200), 9, 1)
            if self.hovering(csw):
                self.hover_hint = "Colour of the label (so it never blends into the background)"
            self.hit(csw, lambda mx, my: self.open_picker("cap", (self.r_right.x - 248, y)))
            y += 44
        self.divider(x, y, w)
        y += 12
        if o.kind == "rect":
            self.txt("Corner radius", x, y + 6, self.f11, COLOR_MUTED)
            self.field((x + w - 96, y, 96, 28), f"{o.radius:g}",
                       lambda v: [setattr(s, "radius", clamp(v, 0, min(s.w, s.h) / 2)) for s in self.sel if s.kind == "rect"], "radius", numeric=True,
                       hint="Rounds the corners. Resizing does not change it. You can also drag the white dots at the corners")
            y += 38
        if o.kind == "polygon":
            self.txt("Corners", x, y + 6, self.f11, COLOR_MUTED)
            self.field((x + w - 96, y, 96, 28), f"{int(o.sides)}", lambda v: [setattr(s, "sides", int(clamp(v, 3, 24))) for s in self.sel if s.kind == "polygon"],
                       "sides", numeric=True, hint="Number of corners (3 = triangle, 5 = pentagon ...)")
            y += 38
        if o.kind == "bone":                                          # a limit for how far the joint may bend, drawn as an arc
            on = bool(o.rot_limit)
            self.checkbox(x, y + 2, on, lambda mx, my: setattr(o, "rot_limit", None if o.rot_limit else (-90.0, 90.0)), "Limit how far this joint may bend")
            self.txt("Bend limit", x + 28, y + 3, self.f11)
            if on:
                y += 30
                self.txt("Min", x, y + 6, self.f11, COLOR_MUTED)
                self.field((x + 30, y, 64, 28), f"{o.rot_limit[0]:g}", lambda v: setattr(o, "rot_limit", (clamp(v, -360, o.rot_limit[1]), o.rot_limit[1])), "lim_min", numeric=True)
                self.txt("Max", x + 106, y + 6, self.f11, COLOR_MUTED)
                self.field((x + 138, y, 64, 28), f"{o.rot_limit[1]:g}", lambda v: setattr(o, "rot_limit", (o.rot_limit[0], clamp(v, o.rot_limit[0], 360))), "lim_max", numeric=True)
            y += 38
        self.heading(x, y, "Arrange", "Align to")
        y += 28
        if len(self.sel) >= 2:                                         # two or more objects: align to the artboard or to each other
            for i, (key, n) in enumerate((("artboard", "Artboard"), ("selection", "Selection"))):
                self.button((x + i * (w // 2 + 2), y, w // 2 - 2, 26), n, lambda mx, my, key=key: setattr(self, "align_to", key),
                            active=self.align_to == key, font=self.f11, hint="Align to the artboard, or to the selected objects")
            y += 32
        kinds = ("left", "hcenter", "right", "top", "vcenter", "bottom")
        bs = max(22, min(28, (w - 10) // 6))
        gap = max(1, (w - 6 * bs) // 5)
        to = "the selected objects" if (len(self.sel) >= 2 and self.align_to == "selection") else "the artboard"
        for i, kind in enumerate(kinds):
            rc = self.flat_button((x + i * (bs + gap), y, bs, bs), lambda mx, my, k=kind: self.align(k),
                                  {"hcenter": f"Centre horizontally on {to}", "vcenter": f"Centre vertically on {to}"}.get(kind, f"Align to the {kind} edge of {to}"))
            if not draw_ui_icon(self.screen, "align_" + kind, rc.inflate(-4, -4), (225, 225, 225),
                                "hover" if self.hovering(rc) else "default"):
                draw_arrange_icon(self.screen, kind, rc, (225, 225, 225))
        y += bs + 8
        if not o.owner and o.kind not in ("bone",) and not o.kind.startswith("ctrl") and not o.limit:
            self.divider(x, y, w)                                # alpha matte (e.g. an eye shape that masks the pupil); on a peg / null it masks everything under it
            y += 12
            self.heading(x, y, "Track matte", "alpha")
            y += 28
            self.button((x, y, w - 72, 32), (o.matte or "None"), lambda mx, my: self.matte_menu(o, (mx, my)), radius=8,
                        hint="Show this layer only where another layer is opaque (alpha matte). On a peg or null: everything parented to it is masked together")
            self.caret(x + w - 72 - 16, y + 16, (205, 205, 205))
            self.button((x + w - 64, y, 64, 32), "Invert", lambda mx, my: setattr(o, "matte_inv", not o.matte_inv),
                        active=o.matte_inv, radius=8, hint="Use the opposite of the matte (show where it is transparent)")
            y += 40
            if o.matte:
                self.checkbox(x, y + 4, o.matte_show, lambda mx, my: setattr(o, "matte_show", not o.matte_show),
                              "Keep the matte layer visible too (e.g. the eye under the masked iris)")
                self.txt("Show the matte layer too", x + 28, y + 4)
                y += 32
            y += 4
        if o.limit or (o.kind in ("pill", "rsquare") and any(c.parent is o and c.limit for c in self.objs)):
            self.button((x, y, w, 32), "Joystick setup...", lambda mx, my: self.jwiz_start(),
                        radius=8, hint="A short guide: you move an object to its Up, Down, Left and Right extremes and the joystick follows them exactly")
            y += 44
        if not o.owner and not o.kind.startswith("ctrl") and not self.is_joy(o):
            self.button((x, y, w, 32), "Drive by controller...", lambda mx, my, o=o: self.drive_menu(o, (mx, my)), radius=8,
                        hint="Make this layer follow a joystick / controller; a negative multiplier moves the opposite way (pseudo 3D)")
            y += 44
        shapes = [s for s in self.sel if s.kind in ("rect", "ellipse", "polygon")]
        if len(shapes) >= 2:
            self.divider(x, y, w)
            y += 12
            self.heading(x, y, "Pathfinder", "Combine shapes")
            y += 28
            for i, kind in enumerate(("Unite", "Minus Front", "Intersect", "Exclude")):
                bx = x + i * (40 + gap)
                rc = self.flat_button((bx, y, 40, 40), lambda mx, my, k=kind: self.msg(f"Pathfinder {k}: coming soon (needs vector paths)"),
                                      f"Pathfinder: {kind}")
                draw_pathfinder_icon(self.screen, kind, rc)
                self.txt(kind, bx + 20, y + 50, self.f11, COLOR_TEXT, center=True)
            y += 72
        if o.kind in ("null", "ctrl"):
            self.divider(x, y, w)
            y += 12
            self.heading(x, y, "Controller")
            self.txt("Link objects to this layer, or use Schematic.", x, y + 24, self.f11, COLOR_MUTED)
        if o.kind in VECTOR_KINDS:
            self.divider(x, y, w)
            y += 12
            y = self.paint_section(x, y, w, o, "stroke")
            y += 8
            y = self.paint_section(x, y, w, o, "fill")
        self._content_end = max(self._content_end, y)

    def align(self, kind):
        objs = [o for o in self.sel if not o.locked]
        boxes = {}
        for o in objs:
            q = [self.s2a(*p) for p in self.box_pts(o, 0)]
            boxes[id(o)] = (min(p[0] for p in q), max(p[0] for p in q), min(p[1] for p in q), max(p[1] for p in q))
        if len(objs) >= 2 and self.align_to == "selection":              # align the objects to each other
            ref = (min(b[0] for b in boxes.values()), max(b[1] for b in boxes.values()),
                   min(b[2] for b in boxes.values()), max(b[3] for b in boxes.values()))
        else:
            ref = (0, self.aw, 0, self.ah)
        for o in objs:
            x1, x2, y1, y2 = boxes[id(o)]
            x, y = self.world(o, self.frame)[:2]
            dx = dy = 0.0
            if kind == "left":
                dx = ref[0] - x1
            elif kind == "hcenter":
                dx = (ref[0] + ref[1]) / 2 - (x1 + x2) / 2
            elif kind == "vcenter":
                dy = (ref[2] + ref[3]) / 2 - (y1 + y2) / 2
            elif kind == "right":
                dx = ref[1] - x2
            elif kind == "top":
                dy = ref[2] - y1
            else:
                dy = ref[3] - y2
            self.set_world_pos(o, x + dx, y + dy)

    def toggle_link_mode(self, mx=0, my=0):
        self.link_mode = not self.link_mode
        self.msg("Click the object that should become the parent (Esc cancels)" if self.link_mode else "Link cancelled")

    def draw_layers(self, r):
        x, y, w = r.x + 8, r.y + 40, r.w - 16
        self.button((x, y, w, 28), "+ New...", lambda mx, my: setattr(self, "layer_dlg", True), radius=14,
                    hint="New layer: choose vector or raster")
        y += 36
        for o in self.objs:
            row = pygame.Rect(x, y, w, 32)
            if o in self.sel:
                self.rrect(row, (56, 60, 72), 8)
            elif o is self.hover:
                self.rrect(row, (36, 46, 90), 8)
            self.row_rects.append((row, o))
            self.hit(row, lambda mx, my, o=o: (self.layer_click(o), self.layer_double_click(o)) and None)
            eye = pygame.Rect(x + 4, y + 4, 24, 24)
            self.eye_icon(eye.centerx, eye.centery, (220, 220, 220) if o.visible else (80, 80, 80))
            if self.hovering(eye):
                self.hover_hint = "Show / hide layer"
            self.hit(eye, lambda mx, my, o=o: self.toggle_flag(o, "visible"))
            lk = pygame.Rect(x + 32, y + 4, 24, 24)
            self.lock_icon(lk.centerx, lk.centery, (220, 220, 220) if o.locked else (80, 80, 80), o.locked)
            if self.hovering(lk):
                self.hover_hint = "Lock layer (locked layers cannot be picked on the artboard)"
            self.hit(lk, lambda mx, my, o=o: self.toggle_flag(o, "locked"))
            rd = pygame.Rect(x + 60, y + 4, 24, 24)
            pygame.draw.circle(self.screen, COLOR_TEAL if o.render else (80, 80, 80), rd.center, 6, 0 if o.render else 2)
            if self.hovering(rd):
                self.hover_hint = "Render: include this layer in the final render"
            self.hit(rd, lambda mx, my, o=o: setattr(o, "render", not o.render))
            pygame.draw.circle(self.screen, self.display_label_color(o), (x + 98, y + 16), 5)
            rid = f"rename_{id(o)}"
            if self.edit and self.edit.get("id") == rid:
                self.field((x + 108, y + 4, w - 112, 24), o.name, lambda s, o=o: self.rename_obj(o, s), rid)
            else:
                self.txt(o.name + ("  > " + o.parent.name if o.parent else ""), x + 112, y + 9)
            y += 36

    def draw_library(self, r):
        x, y, w = r.x + 16, r.y + 40, r.w - 32
        for i, m in enumerate(("Objects", "Explorer")):
            self.button((x + i * (w // 2 + 2), y, w // 2 - 2, 28), m, lambda mx, my, m=m: setattr(self, "lib_mode", m),
                        active=self.lib_mode == m, radius=14,
                        hint="Saved objects" if m == "Objects" else "Browse files on your disk and import them as footage")
        y += 36
        if self.lib_mode == "Explorer":
            self.draw_explorer(r, x, y, w)
            return
        self.button((x, y, w // 2 - 4, 32), "Save selected", self.lib_save_selected, radius=8,
                    hint="Save the selected objects in the library (you can also drag a layer from the timeline into this panel)")
        self.button((x + w // 2 + 4, y, w // 2 - 4, 32), "From project...", lambda mx, my: self.open_dialog(
            "LIBRARY", "Import objects from a project", PROJECTS_DIR, "", "Import", self.import_to_library, dirs=True), radius=8)
        y += 42
        folders = [e["_folder"] for e in self.library if "_folder" in e]
        cx = x                                                       # folder chips
        for name, val in [("All", None)] + [(f, f) for f in folders] + [("+ Folder", "__new__")]:
            tw = self.f11.size(name)[0] + 22
            if cx + tw > x + w:
                cx, y = x, y + 30
            rc = pygame.Rect(cx, y, tw, 26)
            if val == "__new__":
                self.button(rc, name, lambda mx, my: self.begin_edit("libfolder", "", self.lib_add_folder), radius=13, font=self.f11,
                            hint="New folder: type a name and press Enter")
            else:
                self.button(rc, name, lambda mx, my, v=val: setattr(self, "lib_folder", v), active=self.lib_folder == val, radius=13, font=self.f11)
                if val is not None:
                    self.hit(rc, lambda mx, my, v=val: self.lib_folder_menu(v, (mx, my)), (3,))
            cx += tw + 6
        y += 34
        if self.edit and self.edit.get("id") == "libfolder":
            self.field((x, y, w, 28), "", self.lib_add_folder, "libfolder")
            y += 34
        vis = [i for i, e in enumerate(self.library) if "_folder" not in e and (self.lib_folder is None or e.get("lib_folder") == self.lib_folder)]
        self._lib_visible = vis
        self.lib_sel &= set(vis)
        if self.lib_sel:
            self.button((x, y, w // 2 - 4, 28), f"Insert ({len(self.lib_sel)})", lambda mx, my: self.lib_insert_selected(), color=COLOR_ACCENT_L,
                        radius=14, font=self.f11, hint="Put the selected objects in the scene (or double-click / drag one to the viewer)")
            self.button((x + w // 2 + 4, y, w // 2 - 4, 28), f"Delete ({len(self.lib_sel)})", lambda mx, my: self.lib_delete_selected(), radius=14,
                        font=self.f11)
            y += 36
        if not vis:
            self.txt("Nothing here yet.", x, y, self.f11, COLOR_MUTED)
            self.txt("Save the selected objects, drag a layer", x, y + 16, self.f11, COLOR_MUTED)
            self.txt("from the timeline here, or import objects", x, y + 32, self.f11, COLOR_MUTED)
            self.txt("from another project.", x, y + 48, self.f11, COLOR_MUTED)
            return
        cw = (w - 8) // 2
        pc = self.push_clip(pygame.Rect(r.x, y, r.w, r.bottom - y))
        for n, idx in enumerate(vis[self.lib_scroll * 2:]):
            cx, cy = x + (n % 2) * (cw + 8), y + (n // 2) * 104
            if cy > r.bottom:
                break
            card = pygame.Rect(cx, cy, cw, 96)
            sel = idx in self.lib_sel
            self.rrect(card, COLOR_ACCENT if sel else (COLOR_HOVER if self.hovering(card) else COLOR_BTN), 12)
            d = self.library[idx]
            th = pygame.Rect(card.x + 8, card.y + 8, card.w - 16, 56)
            lo = self.lib_obj(idx)
            if lo is not None:
                self.node_thumb(lo, th)                                  # the real picture of the object
            else:
                self.rrect(th, tuple(d.get("fill", (60, 60, 64))), 8)
            self.txt(d["name"][:18], card.centerx, card.bottom - 16, self.f11, center=True)
            self.hit(card, lambda mx, my, idx=idx: self.lib_click(idx, mx, my))
            self.hit(card, lambda mx, my, idx=idx: self.lib_card_menu(idx, (mx, my)), (3,))
        self.pop_clip(pc)

    # ---------------------------------------------------------------- footage
    def footage_empty_click(self):
        now = pygame.time.get_ticks()
        if now - self._ft_t < 450:
            self.show_explorer()
        self._ft_t = now

    def draw_footage(self, r, x, y, w):
        comp_name = getattr(self, "active_comp", "Main") or "Main"
        fps_val = getattr(self, "fps", 24)
        tot_frames = max(1, int(getattr(self, "total", 72)))
        dur_sec = tot_frames / max(1, fps_val)
        mins, secs = int(dur_sec // 60), dur_sec % 60
        hr = pygame.Rect(x, y, w, 52)
        self.rrect(hr, COLOR_FIELD, 8)
        self.rrect(hr, COLOR_LINE, 8, 1)
        th_comp = pygame.Rect(hr.x + 5, hr.y + 5, 56, 42)
        self.rrect(th_comp, COLOR_ARTBOARD, 6)
        self.txt(comp_name[:22], hr.x + 68, hr.y + 5, self.fb)
        self.txt(f"{self.aw} x {self.ah} (1.00)", hr.x + 68, hr.y + 21, self.f11, COLOR_MUTED)
        self.txt(f"00:{mins:02d}:{secs:04.1f}, {fps_val} fps", hr.x + 68, hr.y + 34, self.f11, COLOR_MUTED)
        y += 58

        search = pygame.Rect(x, y, w, 26)
        self.field(search, self.foot_q, lambda s: setattr(self, "foot_q", s), "foot_search",
                   hint="Search footage", field_color=COLOR_FIELD)
        y += 32

        area = pygame.Rect(r.x + 8, y, r.w - 16, max(24, r.bottom - y - 48))
        self.hit(area, lambda mx, my: setattr(self, "ctx", {"pos": (mx, my), "items": [
            ("Import…", self.show_explorer), ("Delete unused footage", self.delete_unused_footage)]}), (3,))
        used = {o.src for o in self.objs if o.src is not None}
        pc = self.push_clip(area)
        entries = [fo for fo in self.footage if not self.foot_q.strip() or self.foot_q.lower() in fo["name"].lower()]
        if self.foot_view == "grid":
            cw, ch, gap = max(72, (area.w - 12) // 2), 84, 10
            start = self.foot_scroll * 2
            visible = entries[start:]
            cards = []
            for i, fo in enumerate(visible):
                col, row = i % 2, i // 2
                rc = pygame.Rect(area.x + col * (cw + gap), area.y + row * (ch + gap), cw, ch)
                if rc.y > area.bottom:
                    break
                cards.append((rc, fo))
            for rc, fo in cards:
                fid = fo["id"]
                is_sel = fid == self.foot_sel or fid in self.foot_multi
                bg = COLOR_ACCENT if is_sel else (COLOR_HOVER if self.hovering(rc) else COLOR_BTN)
                self.rrect(rc, bg, 8)
                self.footage_thumb(fo, pygame.Rect(rc.x + 6, rc.y + 6, rc.w - 12, 48))
                self.txt(fo["name"][:16], rc.x + 6, rc.y + 60, self.f11)
                self.hit(rc, lambda mx, my, fid=fid: self.footage_click(fid, mx, my))
                self.hit(rc, lambda mx, my, fid=fid: self.footage_menu(fid, (mx, my)), (3,))
        else:
            visible = entries[self.foot_scroll:]
            for i, fo in enumerate(visible):
                rc = pygame.Rect(area.x, area.y + i * 38, area.w, 34)
                if rc.y > area.bottom:
                    break
                fid = fo["id"]
                is_sel = fid == self.foot_sel or fid in self.foot_multi
                bg = COLOR_ACCENT if is_sel else (COLOR_HOVER if self.hovering(rc) else COLOR_BTN)
                self.rrect(rc, bg, 7)
                th = pygame.Rect(rc.x + 4, rc.y + 3, 36, 28)
                self.footage_thumb(fo, th)
                pcl = self.push_clip((rc.x + 46, rc.y, rc.w - 50, rc.h))
                self.txt(fo["name"], rc.x + 48, rc.y + 2, self.f11)
                self.txt(fo["type"].capitalize() + (" · unused" if fid not in used else ""), rc.x + 48, rc.y + 18, self.f11, COLOR_MUTED)
                self.pop_clip(pcl)
                self.hit(rc, lambda mx, my, fid=fid: self.footage_click(fid, mx, my))
                self.hit(rc, lambda mx, my, fid=fid: self.footage_menu(fid, (mx, my)), (3,))
        if not entries:
            self.txt("No matching footage.", area.x + 4, area.y + 6, self.f11, COLOR_MUTED)
        self.pop_clip(pc)

        bottom = r.bottom - 40
        plus = pygame.Rect(x, bottom, 28, 28)
        self.flat_button(plus, lambda mx, my: setattr(self, "ctx", {"pos": (mx, my), "items": [
            ("Import…", self.show_explorer), ("New solid", self.new_solid),
            ("New text", lambda: self.msg("Text items are not supported yet")),
            ("New project folder", self.create_project_folder)]}), hint="Create or import footage")
        self.draw_footage_glyph(plus, "add")
        folder = pygame.Rect(x + 32, bottom, 28, 28)
        self.flat_button(folder, lambda mx, my: self.create_project_folder(), "New project folder")
        self.draw_footage_glyph(folder, "folder")
        for i, mode in enumerate(("list", "grid")):
            rc = pygame.Rect(x + 64 + i * 32, bottom, 28, 28)
            self.flat_button(rc, lambda mx, my, m=mode: setattr(self, "foot_view", m),
                             f"{mode.capitalize()} view", self.foot_view == mode)
            self.draw_footage_glyph(rc, mode)
        delete = pygame.Rect(x + 128, bottom, 28, 28)
        self.flat_button(delete, lambda mx, my: self.delete_footage(self.foot_sel) if self.foot_sel is not None else None,
                         "Delete selected footage")
        self.draw_footage_glyph(delete, "trash")
        if self.foot_view == "grid":
            rows = (len(entries) + 1) // 2
            self.foot_scroll = int(clamp(self.foot_scroll, 0, max(0, rows - max(1, area.h // 94))))
        else:
            self.foot_scroll = int(clamp(self.foot_scroll, 0, max(0, len(entries) - max(1, area.h // 38))))

    def draw_footage_glyph(self, rc, kind):
        color = (205, 205, 210)
        x, y = rc.center
        if kind == "add":
            pygame.draw.rect(self.screen, color, (x - 7, y - 7, 14, 14), 2, border_radius=3)
            pygame.draw.line(self.screen, color, (x - 4, y), (x + 4, y), 2)
            pygame.draw.line(self.screen, color, (x, y - 4), (x, y + 4), 2)
        elif kind == "folder":
            pygame.draw.lines(self.screen, color, True, [(x - 9, y - 5), (x - 2, y - 5), (x + 1, y - 1),
                                                          (x + 9, y - 1), (x + 8, y + 7), (x - 9, y + 7)], 2)
            pygame.draw.line(self.screen, color, (x - 3, y + 3), (x + 3, y + 3), 2)
            pygame.draw.line(self.screen, color, (x, y), (x, y + 6), 2)
        elif kind == "list":
            for dy in (-5, 0, 5):
                pygame.draw.circle(self.screen, color, (x - 7, y + dy), 1)
                pygame.draw.line(self.screen, color, (x - 3, y + dy), (x + 8, y + dy), 2)
        elif kind == "grid":
            pygame.draw.rect(self.screen, color, (x - 7, y - 7, 14, 14), 2, border_radius=2)
            pygame.draw.line(self.screen, color, (x, y - 6), (x, y + 6), 1)
            pygame.draw.line(self.screen, color, (x - 6, y), (x + 6, y), 1)
        else:
            pygame.draw.rect(self.screen, color, (x - 5, y - 4, 10, 11), 2, border_radius=2)
            pygame.draw.line(self.screen, color, (x - 7, y - 7), (x + 7, y - 7), 2)
            pygame.draw.line(self.screen, color, (x - 2, y - 1), (x - 2, y + 4), 1)
            pygame.draw.line(self.screen, color, (x + 2, y - 1), (x + 2, y + 4), 1)

    def footage_thumb(self, fo, rc):
        self.rrect(rc, (22, 22, 24), 6)
        t = fo["type"]
        if t == "solid":
            self.rrect(rc.inflate(-6, -6), tuple(fo["color"]), 4)
        elif t in ("image", "sequence"):
            path = self.footage_abs(fo, fo["files"][0] if t == "sequence" and fo.get("files") else None)
            sf = self.small_thumb(path, (rc.w - 4, rc.h - 4))
            if sf:
                self.screen.blit(sf, sf.get_rect(center=rc.center))
        elif t == "video":
            draw_icon(self.screen, "play", rc, (200, 200, 205))
        else:
            for k, hh in enumerate((6, 12, 8, 14, 6)):
                pygame.draw.line(self.screen, (200, 200, 205), (rc.x + 8 + k * 6, rc.centery - hh // 2), (rc.x + 8 + k * 6, rc.centery + hh // 2), 2)

    def ex_entries(self):
        try:
            names = sorted(os.listdir(self.ex_dir), key=str.lower)
        except OSError:
            return []
        dirs = [n for n in names if not n.startswith(".") and os.path.isdir(os.path.join(self.ex_dir, n))]
        files = [n for n in names if not n.startswith(".") and os.path.isfile(os.path.join(self.ex_dir, n))]
        out = [("..", "up")] if os.path.dirname(self.ex_dir) != self.ex_dir else []
        return (out + [(n, "dir") for n in dirs] + [(n, "file") for n in files])[:600]

    def ex_open(self, idx, entries):
        name, kind = entries[idx]
        now = pygame.time.get_ticks()
        dbl = self.ex_click[0] == idx and now - self.ex_click[1] < 400
        mods = pygame.key.get_mods()
        if mods & pygame.KMOD_CTRL:
            self.ex_multi ^= {idx}
        elif mods & pygame.KMOD_SHIFT and self.ex_sel is not None:
            a, b = sorted((self.ex_sel, idx))
            self.ex_multi = set(range(a, b + 1))
        else:
            self.ex_multi = {idx}
        self.ex_sel, self.ex_click = idx, (idx, now)
        if not dbl:
            return
        if kind == "file" and len(self.ex_multi) > 1:
            self.import_selected()
            return
        if kind == "up":
            self.ex_dir, self.ex_scroll, self.ex_sel, self.ex_multi = os.path.dirname(self.ex_dir), 0, None, set()
        elif kind == "dir":
            self.ex_dir, self.ex_scroll, self.ex_sel, self.ex_multi = os.path.join(self.ex_dir, name), 0, None, set()
        else:
            self.import_footage(os.path.join(self.ex_dir, name), self.ex_seq)

    def draw_explorer(self, r, x, y, w):
        self.button((x, y, w // 2 - 4, 28), "Project", lambda mx, my: self.set_ex_dir(self.project_dir), radius=8, hint="Jump to the project folder")
        self.button((x + w // 2 + 4, y, w // 2 - 4, 28), "Home", lambda mx, my: self.set_ex_dir(os.path.expanduser("~")), radius=8, hint="Jump to your home folder")
        y += 36
        self.field((x, y, w, 28), self.ex_dir, lambda s: self.set_ex_dir(s), "ex_path", hint="Folder path")
        y += 36
        entries = self.ex_entries()
        self.ex_n = len(entries)
        self.ex_scroll = int(clamp(self.ex_scroll, 0, max(0, len(entries) - 8)))
        area = pygame.Rect(r.x + 8, y, r.w - 16, r.bottom - y - 84)
        pc = self.push_clip(area)
        for k, idx in enumerate(range(self.ex_scroll, len(entries))):
            rc = pygame.Rect(x, y + k * 34, w, 32)
            if rc.y > area.bottom:
                break
            name, kind = entries[idx]
            self.rrect(rc, COLOR_ACCENT if (idx == self.ex_sel or idx in self.ex_multi) else (COLOR_HOVER if self.hovering(rc) else COLOR_PANEL), 8)
            ic = pygame.Rect(rc.x + 4, rc.y + 4, 24, 24)
            full = os.path.join(self.ex_dir, name)
            low = os.path.splitext(name)[1].lower()
            if kind in ("dir", "up"):
                self.rrect((ic.x + 1, ic.y + 6, 22, 15), (190, 160, 90), 4)
                self.rrect((ic.x + 1, ic.y + 3, 10, 6), (190, 160, 90), 2)
            elif low in IMG_EXT and (sf := self.small_thumb(full, (24, 24))):
                self.screen.blit(sf, sf.get_rect(center=ic.center))
            else:
                self.rrect((ic.x + 4, ic.y + 1, 16, 22), (110, 110, 120), 3)
                if low in VID_EXT:
                    draw_icon(self.screen, "play", ic, (230, 230, 235))
            pcl = self.push_clip((rc.x + 32, rc.y, rc.w - 36, rc.h))
            self.txt(name, rc.x + 34, rc.y + 8, self.f12, COLOR_TEXT if kind != "file" or low in IMG_EXT + VID_EXT + AUD_EXT else COLOR_MUTED)
            self.pop_clip(pcl)
            self.hit(rc, lambda mx, my, idx=idx, entries=entries: self.ex_open(idx, entries))
            if kind == "file" and low in IMG_EXT + VID_EXT + AUD_EXT:
                self.hit(rc, lambda mx, my, full=full: setattr(self, "ctx", {"pos": (mx, my), "items": [("Import to footage", lambda: self.import_footage(full, self.ex_seq))]}), (3,))
        self.pop_clip(pc)
        self.checkbox(x, r.bottom - 78, self.ex_seq, lambda mx, my: setattr(self, "ex_seq", not self.ex_seq),
                      "Numbered files (img_001, img_002 ...) are imported as one image sequence")
        self.txt("Import numbered files as a sequence", x + 28, r.bottom - 77, self.f11)
        self.button((x, r.bottom - 46, w, 34), "Import selected", lambda mx, my: self.import_selected(), color=COLOR_ACCENT_L, radius=17,
                    hint="Import the selected files (Shift / Ctrl = several). Double-click a file imports just that one.")

    def set_ex_dir(self, d):
        if d and os.path.isdir(d):
            self.ex_dir, self.ex_scroll, self.ex_sel, self.ex_multi = os.path.abspath(d), 0, None, set()
        else:
            self.msg("Folder not found")

    # --------------------------------------------------------------- transport
    def scrub_readout(self, rect, mx, my):
        def scrub(px, py):
            frame = 1 + (px - rect.x) / max(1, rect.w) * max(0, self.total - 1)
            self.goto(round(clamp(frame, 1, self.total)))
        scrub(mx, my)
        return scrub

    def draw_time_op(self, rect, kind, hint):
        self.rrect(rect, COLOR_HOVER if self.hovering(rect) else COLOR_BTN, 8)
        self.rrect(rect, COLOR_LINE, 8, 1)
        cx, cy = rect.center
        col = (225, 225, 225)
        icon_rect = pygame.Rect(cx - 11, cy - 10, 22, 20)
        if not draw_ui_icon(self.screen, kind, icon_rect, col):
            if kind == "stretch":
                pygame.draw.polygon(self.screen, col, [(cx - 5, cy - 8), (cx + 5, cy - 8), (cx, cy)], 2)
                pygame.draw.polygon(self.screen, col, [(cx - 5, cy + 8), (cx + 5, cy + 8), (cx, cy)], 2)
            elif kind == "repeat":
                pygame.draw.arc(self.screen, col, (cx - 7, cy - 7, 14, 14), 0.3, 2.9, 2)
                pygame.draw.arc(self.screen, col, (cx - 7, cy - 7, 14, 14), 3.45, 6.05, 2)
                pygame.draw.polygon(self.screen, col, [(cx - 8, cy - 1), (cx - 4, cy - 1), (cx - 6, cy + 3)])
                pygame.draw.polygon(self.screen, col, [(cx + 8, cy + 1), (cx + 4, cy + 1), (cx + 6, cy - 3)])
            else:
                pygame.draw.line(self.screen, col, (cx - 7, cy - 3), (cx + 6, cy - 3), 2)
                pygame.draw.polygon(self.screen, col, [(cx + 8, cy - 3), (cx + 3, cy - 7), (cx + 3, cy + 1)])
                pygame.draw.line(self.screen, col, (cx + 7, cy + 4), (cx - 6, cy + 4), 2)
                pygame.draw.polygon(self.screen, col, [(cx - 8, cy + 4), (cx - 3, cy), (cx - 3, cy + 8)])
        if self.hovering(rect):
            self.hover_hint = hint
        self.hit(rect, lambda mx, my, k=kind: self.time_op(k))

    def set_preview_quality(self, q):
        self.preview_q = q
        if self.project_dir:
            self.save_project(quiet=True)

    def draw_transport(self):
        r = self.r_trans
        self.rrect(r, COLOR_PANEL, 12)
        iy = r.y + 4
        self.txt("F", r.x + 16, r.centery - 7, self.f11, COLOR_MUTED)
        frame_box = pygame.Rect(r.x + 32, r.centery - 14, 92, 28)
        self.rrect(frame_box, COLOR_FIELD, 8)
        self.rrect(frame_box, COLOR_LINE, 8, 1)
        self.txt(f"{self.frame}/{self.total}", frame_box.centerx, frame_box.centery, self.f11, center=True)
        self.hit(frame_box, lambda mx, my: self.scrub_readout(frame_box, mx, my))
        if self.hovering(frame_box):
            self.hover_hint = "Drag across the field to scrub frames"
        time_box = pygame.Rect(r.x + 130, r.centery - 14, 72, 28)
        self.rrect(time_box, COLOR_FIELD, 8)
        self.rrect(time_box, COLOR_LINE, 8, 1)
        self.txt(f"{self.frame / self.fps:.2f}s", time_box.centerx, time_box.centery, self.f11, center=True)
        self.hit(time_box, lambda mx, my: self.scrub_readout(time_box, mx, my))
        if self.hovering(time_box):
            self.hover_hint = "Drag across the field to scrub time"
        for i, (kind, hint) in enumerate((("stretch", "Time Stretch"), ("repeat", "Repeat frames"), ("reverse", "Reverse frames"))):
            self.draw_time_op(pygame.Rect(r.x + 212 + i * 34, r.centery - 14, 30, 28), kind, hint)
        qb = pygame.Rect(r.right - 204, r.centery - 14, 92, 28)                     # preview quality: lighter for a slow computer
        self.rrect(qb, COLOR_HOVER if self.hovering(qb) else COLOR_BTN, 8)
        self.rrect(qb, COLOR_LINE, 8, 1)
        self.txt({1: "Full", 2: "1/2", 4: "1/4", 6: "1/6"}.get(self.preview_q, "Full"), qb.x + 14, qb.centery - 7, self.f11)
        self.caret(qb.right - 18, qb.centery, (205, 205, 205))
        self.hit(qb, lambda mx, my: setattr(self, "ctx", {"pos": (qb.x, qb.y - 8), "items": [
            (n, (lambda q=q: self.set_preview_quality(q)), None, self.preview_q == q) for q, n in ((1, "Full"), (2, "1/2"), (4, "1/4"), (6, "1/6"))], "w": 112, "row_h": 22}))
        if self.hovering(qb):
            self.hover_hint = "Preview quality: 1/2, 1/4 or 1/6 draw the scene smaller and enlarge it - the program runs lighter. Rendering is always full quality"
        zb = pygame.Rect(r.right - 104, r.centery - 14, 92, 28)                     # zoom: a drop-down with the scale and Fit
        self.rrect(zb, COLOR_HOVER if self.hovering(zb) else COLOR_BTN, 8)
        self.rrect(zb, COLOR_LINE, 8, 1)
        self.txt(f"{int(round(self.zoom * 100))}%", zb.x + 14, zb.centery - 7, self.f11)
        self.caret(zb.right - 18, zb.centery, (205, 205, 205))
        self.hit(zb, lambda mx, my: setattr(self, "ctx", {"pos": (zb.x, zb.y - 8), "items": [("Fit", lambda: setattr(self, "view_fit", True))] +
                                                           [(f"{p}%", (lambda p=p: self.set_zoom(p / 100)), None, abs(self.zoom * 100 - p) < 1) for p in (25, 50, 75, 100, 150, 200, 400)], "w": 112, "row_h": 22}))
        if self.hovering(zb):
            self.hover_hint = "Zoom of the item"
        items = [("first", lambda mx, my: self.goto(1), "Go to first frame", False),
                 ("prev", lambda mx, my: self.goto(self.frame - 1), "Previous frame (Left)", False),
                 ("pause" if self.playing else "play", self.toggle_play, "Play / pause (Space)", self.playing),
                 ("next", lambda mx, my: self.goto(self.frame + 1), "Next frame (Right)", False),
                 ("last", lambda mx, my: self.goto(self.total), "Go to last frame", False),
                 ("loop", self.toggle_loop, "Loop playback", self.loop),
                 ("sound_on" if getattr(self, "sound_on", True) else "sound_off", self.toggle_sound, "Toggle audio", getattr(self, "sound_on", True)), None,
                 ("chev_l", lambda mx, my: self.jump_key(-1), "Previous keyframe", False),
                 ("key", self.key_here, "Set keyframe on the selected layer(s) at the playhead (K)", self.has_key_at_playhead()),
                 ("chev_r", lambda mx, my: self.jump_key(1), "Next keyframe", False),
                 ("key_auto", self.toggle_auto_key, "Auto Key: every change of position, rotation, scale or opacity makes a keyframe", self.auto_key),
                 ("key_g", self.toggle_global_key, "Global keyframe: when on, K sets a keyframe on every layer", self.global_key),
                 ("key_x", self.delete_keys_here, "Delete keyframes at the playhead on the selected layers", False),
                 ("key_all", self.select_keys_frame, "Select all keyframes at the playhead", False)]
        total = sum(16 if it is None else 36 for it in items)
        x = r.centerx - total // 2
        for it in items:
            if it is None:
                pygame.draw.line(self.screen, COLOR_LINE, (x + 8, r.y + 8), (x + 8, r.bottom - 8))
                x += 16
                continue
            icon, fn, hint, act = it
            self.icon_button((x + 2, iy + 2, 32, 32), icon, fn, act, hint)
            x += 36

    # -------------------------------------------------------------------- menus
    def draw_menu_bar(self):
        x = 16
        for name in MENU_NAMES:
            w = self.f12.size(name)[0]
            rc = pygame.Rect(x - 8, 4, w + 16, 24)
            if self.menu_open == name:
                self.rrect(rc, COLOR_HOVER, 8)
            elif self.menu_open and self.hovering(rc):
                self.menu_open = name
            self.txt(name, x, 9)
            self.hit(rc, lambda mx, my, n=name: setattr(self, "menu_open", None if self.menu_open == n else n))
            x += w + 24
        widths = [self.f11.size(w)[0] + 32 for w in WORKSPACES]          # pills grow with their text
        wx = self.W - sum(widths) - 4 * len(WORKSPACES) - 8
        for ws, ww in zip(WORKSPACES, widths):
            self.button((wx, 4, ww, 24), ws, lambda mx, my, w=ws: setattr(self, "workspace", w),
                        active=ws == self.workspace, radius=12, font=self.f11, hint=f"{ws} workspace")
            wx += ww + 4

    def menu_items(self, name):
        soon = lambda n: (lambda: self.msg(f"{n}: coming soon"))          # noqa
        tog = lambda k: (lambda: self.view.__setitem__(k, not self.view[k]))  # noqa
        V = self.view
        return {
            "File": [("New Project...", lambda: self.guard(lambda: self.enter_start("new")), "", None),
                     ("Open Project...", lambda: self.guard(lambda: self.enter_start("load")), "", None), None,
                     ("Save Project", self.save_project, "Ctrl+S", None), ("Save As...", soon("Save As"), "", None), None,
                     ("Import Script...", self.open_script_dialog, "", None),
                     ("Import Asset...", self.show_explorer, "", None),
                     ("Export Render...", self.open_render, "Ctrl+M", None), None,
                     ("Close Project", lambda: self.guard(lambda: self.enter_start("load")), "", None),
                     ("Quit", self.request_quit, "", None)],
            "Edit": [("Undo", self.undo, "Ctrl+Z", None), ("Redo", self.redo, "Ctrl+Shift+Z", None), None,
                     ("Duplicate", self.duplicate_selected, "Ctrl+D", None),
                     ("Delete", self.delete_selected, "Del", None),
                     ("Select All", lambda: setattr(self, "sel", list(self.objs)), "Ctrl+A", None), None,
                     ("Preferences...", lambda: setattr(self, "prefs_open", True), "", None),
                     ("Keyboard Shortcuts...", lambda: self.open_info("KEYBOARD SHORTCUTS", SHORTCUTS), "", None)],
            "Composition": [("New Composition...", self.open_new_comp, "Ctrl+N", None),
                            ("Edit Composition...", self.open_edit_comp, "Ctrl+K", None)],
            "Object": [("New Drawing / Peg / Null...", lambda: setattr(self, "layer_dlg", True), "", None),
                       ("New Peg", lambda: self.new_obj("peg", self.aw // 2, self.ah // 2), "", None),
                       ("Generate Body Drawing Layers", self.generate_body_layers, "", None),
                       ("Generate Bones Structure", self.generate_bones_structure, "", None),
                       ("Do the Rig", self.do_rig, "", None),
                       ("Joystick Setup...", self.jwiz_start, "", None),
                       ("Edit Drawing without the Rig", self.enter_rest_edit, "", None),
                       ("Create Skeleton from Selection", self.skeleton_from_selection, "", None), None,
                       ("Group", self.group_selected, "Ctrl+G", None), ("Ungroup", self.ungroup_selected, "", None),
                       ("Fold Layers", self.fold_selected, "", None),
                       ("Pre-compose...", self.precompose_selected, "", None),
                       ("Separate Composition", self.unprecompose_selected, "", None), None,
                       ("Link to Parent", self.toggle_link_mode, "", None),
                       ("Unlink", lambda: [self.unlink(o) for o in self.sel], "", None),
                       ("Lock / Unlock", lambda: [setattr(o, "locked", not o.locked) for o in self.sel], "", None),
                       ("Hide / Show", lambda: [setattr(o, "visible", not o.visible) for o in self.sel], "", None), None,
                       ("Track Matte (mask)...", lambda: self.matte_menu(self.psel, pygame.mouse.get_pos()) if self.psel else self.msg("Select a layer first"), "", None)],
            "Type": [("Add Text Layer", soon("Text Layer"), "", None), ("Character...", soon("Character"), "", None)],
            "Effects": [(n, soon(n), "", None) for n in ("Blur", "Glow", "Drop Shadow", "Grain", "Tint")] +
                       [None, ("Open Fx Workspace", lambda: setattr(self, "workspace", "Fx"), "", None)],
            "View": [("Fullscreen (Tab)", self.toggle_fullscreen, "Tab", getattr(self, "fullscreen", False)),
                     ("Camera View", tog("camera"), "", V["camera"]), ("Safe Zone", tog("safe"), "", V["safe"]), ("Grid 3x3", tog("grid3"), "", V["grid3"]),
                     ("Grayscale", tog("gray"), "", V["gray"]), ("3D View", soon("3D View"), "", None),
                     ("Onion Skin", tog("onion"), "", V["onion"]), ("Render Preview", tog("render"), "", V["render"]), None,
                     ("Set Work Area In", lambda: setattr(self, "work_in", self.frame), "I", None),
                     ("Set Work Area Out", lambda: setattr(self, "work_out", self.frame), "O", None),
                     ("Clear Work Area", lambda: (setattr(self, "work_in", None), setattr(self, "work_out", None)), "", None), None,
                     ("Fit to Window", lambda: setattr(self, "view_fit", True), "Home", None)],
            "Tools": [(TOOL_INFO[t][0], (lambda t=t: self.set_tool(t)), TOOL_INFO[t][1], self.tool == t) for s in SLOTS if s for t in s],
            "Panels": [("Toolbox", lambda: self.toggle_dock("toolbox"), "", "toolbox" not in self.hidden),
                       ("Footage", lambda: self.toggle_dock("left"), "", "left" not in self.hidden),
                       ("Timeline", lambda: self.toggle_dock("timeline"), "", "timeline" not in self.hidden), None,
                       ("Properties", lambda: self.open_right("Properties"), "", "right" not in self.hidden and self.right_tab == "Properties"),
                       ("Library", lambda: self.open_right("Library"), "", "right" not in self.hidden and self.right_tab == "Library"), None,
                       ("Level Strip", lambda: setattr(self, "workspace", "Drawing"), "", None),
                       ("Schematic", lambda: setattr(self, "workspace", "Schematic"), "", None),
                       ("Workspace  ▸", self.open_workspace_menu, "", None)],
        }[name]

    def open_workspace_menu(self):
        self.ctx = {"pos": pygame.mouse.get_pos(), "items": [
            ("Save Workspace", self.save_workspace),
            ("Load Workspace  ▸", self.open_workspace_load_menu),
            ("Set as Default Workspace", self.set_default_workspace)]}

    def open_workspace_load_menu(self):
        names = sorted(self.workspace_presets)
        items = [(name, lambda name=name: self.load_workspace(name)) for name in names]
        if not items:
            items = [("No saved workspaces", lambda: self.msg("Save a workspace first"))]
        self.ctx = {"pos": pygame.mouse.get_pos(), "items": items}

    def draw_menu_dropdown(self):
        name = self.menu_open
        if not name:
            return
        items = self.menu_items(name)
        x = 8
        for n in MENU_NAMES:
            if n == name:
                break
            x += self.f12.size(n)[0] + 24
        h = sum(8 if it is None else 24 for it in items) + 8
        box = pygame.Rect(x, 32, 248, h)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "menu_open", None))
        self.popup_frame(box)
        self.hit(box, lambda mx, my: None)
        y = box.y + 4
        for it in items:
            if it is None:
                pygame.draw.line(self.screen, COLOR_LINE, (box.x + 12, y + 4), (box.right - 12, y + 4))
                y += 8
                continue
            label, fn, key, chk = it
            rc = pygame.Rect(box.x + 4, y, box.w - 8, 24)
            if self.hovering(rc):
                self.rrect(rc, COLOR_HOVER, 8)
            if chk:
                pygame.draw.lines(self.screen, (255, 255, 255), False, [(rc.x + 8, rc.y + 12), (rc.x + 11, rc.y + 15), (rc.x + 16, rc.y + 8)], 2)
            self.txt(label, rc.x + 24, rc.y + 5)
            self.txt(key, rc.right - 8, rc.y + 5, self.f11, COLOR_MUTED, right=True)
            self.hit(rc, lambda mx, my, fn=fn: (setattr(self, "menu_open", None), fn())[0] if False else self.run_menu(fn))
            y += 24

    def matte_menu(self, o, pos):
        ok = ("vlayer", "rlayer", "rect", "ellipse", "polygon", "image", "line", "brush", "pill", "rsquare")   # no pegs, nulls, bones, controllers
        names = [x.name for x in self.objs if x is not o and x.kind in ok][:16]
        self.ctx = {"pos": pos, "items": [("None", lambda: setattr(o, "matte", None), None, not o.matte)] +
                    [(n, (lambda n=n: setattr(o, "matte", n)), None, o.matte == n) for n in names]}

    def draw_quit_dlg(self):
        q = self.quit_dlg
        if not q:
            return
        box = pygame.Rect(0, 0, 460, 200)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: None, (1, 2, 3))
        self.rrect(box, (32, 34, 40), 16)
        self.rrect(box, (70, 70, 78), 16, 1)
        self.hit(box, lambda mx, my: None, (1, 2, 3))
        self.txt("Unsaved changes", box.x + 24, box.y + 20, self.f20)
        self.txt(f"Save the changes to \"{self.project_name}\" first?", box.x + 24, box.y + 64, self.f12)
        self.txt("Discard Changes closes without saving.", box.x + 24, box.y + 88, self.f11, COLOR_MUTED)

        def finish(save):
            self.quit_dlg = None
            if save:
                self.save_project(quiet=True)
            q["after"]()
        by = box.bottom - 24 - 36
        self.button((box.x + 24, by, 100, 36), "Cancel", lambda mx, my: setattr(self, "quit_dlg", None), radius=18)
        self.button((box.right - 24 - 120 - 148, by, 140, 36), "Discard Changes", lambda mx, my: finish(False), radius=18)
        self.button((box.right - 24 - 120, by, 120, 36), "Save", lambda mx, my: finish(True), color=COLOR_ACCENT_L, radius=18, font=self.fb)

    def draw_marker_dlg(self):
        m = self.marker_dlg
        if not m:
            return
        box = pygame.Rect(0, 0, 420, 250)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "marker_dlg", None))
        self.rrect(box, (32, 34, 40), 16)
        self.rrect(box, (70, 70, 78), 16, 1)
        self.hit(box, lambda mx, my: None)
        self.txt(f"Marker at frame {m['f']}", box.x + 24, box.y + 20, self.f20)
        self.field((box.x + 24, box.y + 64, box.w - 48, 32), m["text"], lambda s: m.__setitem__("text", s), "marker_text", hint="Marker text")
        for i, (n, c) in enumerate(self.label_list):
            sw = pygame.Rect(box.x + 24 + (i % 8) * 46, box.y + 112 + (i // 8) * 40, 36, 32)
            self.rrect(sw, c, 8)
            if list(c) == list(m["color"]):
                self.rrect(sw, (255, 255, 255), 8, 2)
            self.hit(sw, lambda mx, my, c=c: m.__setitem__("color", list(c)))
        self.button((box.x + 24, box.bottom - 24 - 32, 100, 32), "Delete", lambda mx, my: (self.markers.remove(m) if m in self.markers else None, setattr(self, "marker_dlg", None)), radius=16)
        self.button((box.right - 24 - 100, box.bottom - 24 - 32, 100, 32), "Done", lambda mx, my: setattr(self, "marker_dlg", None), color=COLOR_ACCENT_L, radius=16)

    def draw_comp_dialog(self):
        d = self.comp_dlg
        if not d:
            return
        box = pygame.Rect(0, 0, 560, 360)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: None, (1, 2, 3))
        # [KK] spójny styl okienka dialogowego z resztą paneli/okien
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None, (1, 2, 3))
        self.txt("New Composition" if d["new"] else "Edit Composition", box.x + 24, box.y + 18, self.f20)
        self.txt("Composition Name", box.x + 24, box.y + 62, self.f11, COLOR_MUTED)
        self.field((box.x + 160, box.y + 54, box.w - 184, 32), d["name"], lambda s: d.__setitem__("name", s), "comp_name")
        self.txt("Preset", box.x + 24, box.y + 110, self.f11, COLOR_MUTED)
        preset = FORMATS[d["preset"]][0]
        self.button((box.x + 160, box.y + 98, 248, 32), preset, lambda mx, my: setattr(self, "ctx", {
            "pos": (box.x + 160, box.y + 132), "w": 248,
            "items": [(label, lambda i=i: self.comp_choose_format(i), None, d["preset"] == i) for i, (label, _, _) in enumerate(FORMATS)]}), radius=8)
        self.txt("Width", box.x + 24, box.y + 158, self.f11, COLOR_MUTED)
        self.field((box.x + 160, box.y + 146, 112, 32), d["w"], lambda v: self.comp_dimension("w", v), "comp_w", numeric=True, center=True)
        self.txt("Height", box.x + 296, box.y + 158, self.f11, COLOR_MUTED)
        self.field((box.x + 360, box.y + 146, 112, 32), d["h"], lambda v: self.comp_dimension("h", v), "comp_h", numeric=True, center=True)
        self.checkbox(box.x + 160, box.y + 190, d["lock"], self.comp_toggle_lock, "Lock width and height proportions")
        self.txt("Lock aspect ratio", box.x + 184, box.y + 191, self.f11)
        self.txt("Background", box.x + 24, box.y + 240, self.f11, COLOR_MUTED)
        sw = pygame.Rect(box.x + 160, box.y + 228, 36, 32)
        self.rrect(sw, d["color"], 7)
        # [KK] delikatniejsza ramka próbki koloru zamiast jasnego (200, 200, 200)
        self.rrect(sw, COLOR_LINE, 7, 1)
        self.hit(sw, lambda mx, my: self.open_picker("comp_bg", (box.x + 184, box.y + 218)))
        self.field((box.x + 208, box.y + 228, 120, 32), rgb_to_hex(d["color"]),
                   lambda s: d.__setitem__("color", hex_to_rgb(s) or d["color"]), "comp_color")
        by = box.bottom - 24 - 36
        self.button((box.x + 24, by, 100, 36), "Cancel", lambda mx, my: setattr(self, "comp_dlg", None), radius=18)
        self.button((box.right - 24 - 132, by, 132, 36), "Create" if d["new"] else "Save", self.save_comp_dialog,
                    color=COLOR_ACCENT_L, radius=18, font=self.fb)


    def draw_suggestions(self):
        sg = self.expr_suggestions()
        if not sg or not self.edit or "rect" not in self.edit:
            return
        r = self.edit["rect"]
        box = pygame.Rect(r.x, r.bottom + 2, max(r.w, 220), 24 * len(sg) + 8)
        # [KK] spójny odcień tła i ramki podpowiedzi ekspresji z palety motywu
        self.rrect(box, COLOR_HEAD, 10)
        self.rrect(box, COLOR_LINE, 10, 1)
        for i, (label, rep, ins) in enumerate(sg):
            rc = pygame.Rect(box.x + 4, box.y + 4 + i * 24, box.w - 8, 24)
            if i == min(self.sugg_i, len(sg) - 1):
                self.rrect(rc, COLOR_ACCENT, 8)
            self.txt(label, rc.x + 10, rc.y + 5, self.f12)
            self.sugg_rects.append((rc, i))
        self.txt("Tab = insert", box.right - 8, box.bottom - 18, self.f11, COLOR_MUTED, right=True)

    def draw_rename_dlg(self):
        d = self.rename_dlg
        if not d:
            return
        box = pygame.Rect(0, 0, 520, 360)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: None, (1, 2, 3))
        # [KK] ujednolicona ramka i tło okna dialogowego
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None, (1, 2, 3))
        self.txt(f"Rename  ({len(d['targets'])} layer(s))", box.x + 24, box.y + 20, self.f20)
        self.checkbox(box.right - 130, box.y + 26, d["suffix_on"], lambda mx, my: d.__setitem__("suffix_on", not d["suffix_on"]), "Add the suffix")
        self.txt("Suffix", box.right - 102, box.y + 26)
        fx, fw, y = box.x + 110, box.w - 134, box.y + 72
        self.txt("Replace", box.x + 24, y + 9)
        self.field((fx, y, fw, 32), d["find"], lambda s: d.__setitem__("find", s), "rn_find", hint="The part of the name to replace")
        y += 48
        self.txt("With", box.x + 24, y + 9)
        self.field((fx, y, fw, 32), d["repl"], lambda s: d.__setitem__("repl", s), "rn_repl", hint="What it becomes")
        y += 48
        self.txt("Suffix", box.x + 24, y + 9, color=COLOR_TEXT if d["suffix_on"] else COLOR_MUTED)
        self.field((fx, y, fw, 32), d["suffix"], lambda s: d.__setitem__("suffix", s), "rn_suffix",
                   hint="Appended to every name, e.g. _L. A # becomes a running number: _# gives _1, _2, _3")
        y += 44
        self.txt("# = running number   (_#  ->  _1, _2, _3)", fx, y, self.f11, COLOR_MUTED)
        y += 28
        for o, new in self.rename_preview(d)[:3]:
            self.txt(f"{o.name}   ->   {new}", box.x + 24, y, self.f11)
            y += 18
        by = box.bottom - 24 - 36
        self.button((box.x + 24, by, 110, 36), "Cancel", lambda mx, my: setattr(self, "rename_dlg", None), radius=18)
        self.button((box.right - 24 - 130, by, 130, 36), "Confirm", lambda mx, my: self.apply_rename(), color=COLOR_ACCENT_L, radius=18, font=self.fb)


    def draw_seq_dlg(self):
        d = self.seq_dlg
        if not d:
            return
        box = pygame.Rect(0, 0, 460, 210)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: None, (1, 2, 3))
        # [KK] ujednolicona ramka i tło okna dialogowego
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None, (1, 2, 3))
        self.txt("Numbered images found", box.x + 24, box.y + 20, self.f20)
        self.txt(f"{d['n']} files with consecutive numbers next to this one.", box.x + 24, box.y + 62, self.f12)
        self.checkbox(box.x + 24, box.y + 96, d["as_seq"], lambda mx, my: d.__setitem__("as_seq", not d["as_seq"]), "Import all of them as one image sequence")
        self.txt("Sequence", box.x + 52, box.y + 96)
        self.txt("Off = import only the file you chose, as a single image.", box.x + 24, box.y + 122, self.f11, COLOR_MUTED)
        by = box.bottom - 24 - 36
        self.button((box.x + 24, by, 100, 36), "Cancel", lambda mx, my: setattr(self, "seq_dlg", None), radius=18)
        self.button((box.right - 24 - 120, by, 120, 36), "Import",
                    lambda mx, my: (setattr(self, "seq_dlg", None), self.import_footage(d["path"], as_seq=d["as_seq"])),
                    color=COLOR_ACCENT_L, radius=18, font=self.fb)

    def draw_ease_pop(self):
        p = self.ease_pop
        if not p:
            return
        cols, cw_, ch_ = 4, 84, 78
        rows = (len(EASE_PRESETS) + cols - 1) // cols
        box = pygame.Rect(0, 0, cols * cw_ + 24, rows * ch_ + 56)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "ease_pop", None))
        # [KK] ujednolicona ramka i tło okna popup
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None)
        self.txt("Interpolation of the selected keyframes", box.x + 14, box.y + 14, self.f12)
        for i, (name, e) in enumerate(EASE_PRESETS):
            cell = pygame.Rect(box.x + 12 + (i % cols) * cw_, box.y + 44 + (i // cols) * ch_, cw_ - 6, ch_ - 6)
            self.rrect(cell, COLOR_HOVER if self.hovering(cell) else COLOR_BTN, 10)
            g = pygame.Rect(cell.x + 10, cell.y + 8, cell.w - 20, cell.h - 32)           # the curve, drawn small
            # [KK] ramka wykresu w kolorze linii z motywu
            pygame.draw.rect(self.screen, COLOR_LINE, g, 1, border_radius=4)
            if e[2]:                                                                 # hold: a step
                pts = [(g.x, g.bottom), (g.centerx, g.bottom), (g.centerx, g.y), (g.right, g.y)]
            else:
                pts = [(g.x + t * g.w, g.bottom - ease_t(t, e) * g.h) for t in [i_ / 20 for i_ in range(21)]]
            pygame.draw.lines(self.screen, (235, 235, 240), False, pts, 2)
            self.txt(name, cell.centerx, cell.bottom - 14, self.f11, COLOR_MUTED, center=True)
            self.hit(cell, lambda mx, my, e=e: self.apply_ease(e))


    def draw_jwiz(self, v):
        w = self.jwiz
        if not w:
            return
        kn = self.find(w["knob"])
        tgt = w["target"]
        st = w["step"]
        bar = pygame.Rect(v.x + 24, v.y + 52, min(v.w - 48, 640), 70)
        # [KK] tło paska kreatora z motywu i akcent zamiast sztywnego RGB
        self.rrect(bar, COLOR_HEAD, 18)
        self.rrect(bar, COLOR_ACCENT_L, 18, 2)
        if st == 0:
            msg = "Joystick setup 1/6: click the object that the joystick should move, then press Next"
        elif st <= 4:
            dn = self.JWIZ_STEPS[st - 1][1]
            msg = f"Joystick setup {st + 1}/6: move {tgt} to its {dn} position, then press Set (Skip if it does not move that way)"
        else:
            msg = f"Joystick setup 6/6: {tgt} will follow {w['knob']} between the positions you set"
        self.txt(msg, bar.x + 18, bar.y + 12, self.f12)
        bx = bar.x + 18
        if st == 0:
            self.button((bx, bar.y + 34, 90, 28), "Next", lambda mx, my: self.jwiz_next(), color=COLOR_ACCENT_L, radius=14, font=self.f11)
            bx += 98
        elif st <= 4:
            self.button((bx, bar.y + 34, 90, 28), "Set", lambda mx, my: self.jwiz_set(), color=COLOR_ACCENT_L, radius=14, font=self.f11)
            self.button((bx + 98, bar.y + 34, 90, 28), "Skip", lambda mx, my: w.__setitem__("step", st + 1), radius=14, font=self.f11)
            bx += 196
        else:
            self.button((bx, bar.y + 34, 200, 28), "Create joystick setup", lambda mx, my: self.jwiz_create(), color=COLOR_ACCENT_L, radius=14, font=self.f11)
            bx += 208
        self.button((bar.right - 106, bar.y + 34, 90, 28), "Cancel", lambda mx, my: setattr(self, "jwiz", None), radius=14, font=self.f11)

    def draw_time_dlg(self):
        d = self.tdlg
        if not d:
            return
        box = pygame.Rect(0, 0, 392, 214 if d["kind"] == "stretch" else 262)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "tdlg", None))
        # [KK] ujednolicona ramka i tło okna dialogowego
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None)
        self.txt("Time Stretch" if d["kind"] == "stretch" else "Repeat", box.x + 24, box.y + 20, self.f20)
        self.txt(f"Selected frames: {d['n']}", box.x + 24, box.y + 58, self.f12, COLOR_MUTED)
        y = box.y + 90
        if d["kind"] == "stretch":
            self.txt("New length (frames)", box.x + 24, y + 6, self.f12)
            self.field((box.right - 24 - 96, y, 96, 30), f"{int(d['new'])}", lambda v: d.__setitem__("new", int(clamp(v, 1, 9999))), "td_new", numeric=True,
                       hint="The selected frames become this many frames long; everything after them moves along")
            y += 42
        else:
            self.txt("Repeat (times)", box.x + 24, y + 6, self.f12)
            self.field((box.right - 24 - 96, y, 96, 30), f"{int(d['times'])}", lambda v: d.__setitem__("times", int(clamp(v, 1, 999))), "td_times", numeric=True,
                       hint="How many times the selected frames are repeated after themselves")
            y += 42
            self.txt("Up to frame (0 = use the times)", box.x + 24, y + 6, self.f12)
            self.field((box.right - 24 - 96, y, 96, 30), f"{int(d['until'])}", lambda v: d.__setitem__("until", int(clamp(v, 0, 99999))), "td_until", numeric=True,
                       hint="Repeat the selected frames until this frame")
            y += 42
        self.button((box.right - 24 - 96, box.bottom - 24 - 30, 96, 30), "Apply", lambda mx, my: self.time_apply(), color=COLOR_ACCENT_L, radius=15)
        self.button((box.right - 24 - 96 - 104, box.bottom - 24 - 30, 96, 30), "Cancel", lambda mx, my: setattr(self, "tdlg", None), radius=15)


    def draw_layer_dlg(self):
        if not self.layer_dlg:
            return
        box = pygame.Rect(0, 0, 600, 270)
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "layer_dlg", False))
        # [KK] ujednolicona ramka i tło okna dialogowego
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None)
        self.txt("New", box.x + 24, box.y + 20, self.f20)
        self.txt("What do you want to create?", box.x + 24, box.y + 52, self.f12, COLOR_MUTED)
        cards = (("vlayer", "Drawing", "A layer to draw", "shapes and strokes in"), ("peg", "Peg", "A parent that moves", "and turns its children"),
                 ("null", "Null", "An invisible helper", "to parent things to"), ("solid", "Solid", "A flat colour", "background layer"))
        for i, (kind, title, d1, d2) in enumerate(cards):
            card = pygame.Rect(box.x + 24 + i * 140, box.y + 84, 132, 120)
            self.rrect(card, COLOR_HOVER if self.hovering(card) else COLOR_BTN, 12)
            cx, cy = card.centerx, card.y + 32
            col = (200, 200, 205)
            if kind == "vlayer":
                self.rrect((cx - 22, cy - 14, 28, 24), col, 6, 2)
                pygame.draw.circle(self.screen, col, (cx + 12, cy + 6), 11, 2)
            elif kind == "peg":
                pygame.draw.circle(self.screen, col, (cx, cy), 13, 2)
                pygame.draw.line(self.screen, col, (cx - 18, cy), (cx + 18, cy), 2)
                pygame.draw.line(self.screen, col, (cx, cy - 18), (cx, cy + 18), 2)
            elif kind == "solid":
                self.rrect((cx - 18, cy - 14, 36, 28), COLOR_ACCENT_L, 4)
                self.rrect((cx - 18, cy - 14, 36, 28), col, 4, 2)
            else:
                self.rrect((cx - 14, cy - 14, 28, 28), col, 4, 2)
                pygame.draw.line(self.screen, col, (cx - 8, cy), (cx + 8, cy), 2)
                pygame.draw.line(self.screen, col, (cx, cy - 8), (cx, cy + 8), 2)
            self.txt(title, cx, card.y + 66, self.fb2, center=True)
            self.txt(d1, cx, card.y + 88, self.f11, COLOR_MUTED, center=True)
            self.txt(d2, cx, card.y + 104, self.f11, COLOR_MUTED, center=True)
            self.hit(card, lambda mx, my, k=kind: self.create_from_dialog(k))
        self.button((box.right - 24 - 96, box.bottom - 24 - 28, 96, 28), "Cancel", lambda mx, my: setattr(self, "layer_dlg", False), radius=14)


    def draw_render_dlg(self):
        d = self.render_dlg
        if not d or self.rend_prog:
            return
        box = pygame.Rect(0, 0, 560, min(self.H - 20, 700))
        box.center = (self.W // 2, self.H // 2)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "render_dlg", None))
        # [KK] ujednolicona ramka i tło okna renderowania
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None)
        self.txt("Render", box.x + 24, box.y + 20, self.f20)
        x, y, fx, fw = box.x + 24, box.y + 72, box.x + 136, box.w - 160
        self.txt("Name", x, y + 9)
        self.field((fx, y, fw, 32), d["name"], lambda s: d.__setitem__("name", s), "rd_name")
        y += 48
        self.txt("Format", x, y + 9)
        for i, n in enumerate(("H.264  (.mp4)", "PNG sequence")):
            self.button((fx + i * (fw // 2 + 4), y, fw // 2 - 4, 32), n, lambda mx, my, i=i: d.__setitem__("fmt", i),
                        active=d["fmt"] == i, radius=16)
        y += 48
        self.txt("Range", x, y + 9)
        for i, n in enumerate(("Whole timeline", "Work area (I / O)")):
            self.button((fx + i * (fw // 2 + 4), y, fw // 2 - 4, 32), n, lambda mx, my, i=i: d.__setitem__("range", i),
                        active=d["range"] == i, radius=16)
        y += 48
        self.txt("Path", x, y + 9)
        self.field((fx, y, fw, 32), d["path"], lambda s: d.__setitem__("path", s), "rd_path")
        y += 48
        self.txt("Motion blur", x, y + 9)                                 # the first effect: several moments inside the shutter are averaged
        for i, n in enumerate((1, 4, 8, 16)):
            self.button((fx + i * 52, y, 48, 32), "Off" if n == 1 else str(n), lambda mx, my, n=n: d.__setitem__("mblur", n),
                        active=int(d.get("mblur", 1)) == n, radius=16, font=self.f11, hint="How many moments are blended for every frame (more = smoother, slower)")
        self.txt("Shutter", fx + 4 * 52 + 14, y + 9, self.f11, COLOR_MUTED)
        self.field((fx + 4 * 52 + 70, y, 64, 32), f"{int(d.get('shutter', 180))}", lambda v: d.__setitem__("shutter", int(clamp(v, 1, 720))), "rd_shutter", numeric=True,
                   hint="Shutter angle in degrees: 180 = the shutter is open for half of a frame")
        y += 48
        ff = self.ffmpeg_path()
        self.txt("ffmpeg found - H.264 is ready." if ff else "ffmpeg not found: install it (sudo apt install ffmpeg) for H.264;",
                 fx, y, self.f11, (120, 200, 140) if ff else COLOR_YELLOW)
        if not ff:
            self.txt("until then the render is saved as a PNG sequence.", fx, y + 18, self.f11, COLOR_YELLOW)
        self.txt(f"{self.aw} x {self.ah}, {self.fps} fps, nulls / controllers / bones / pegs are not rendered", fx, y + 40, self.f11, COLOR_MUTED)
        y += 66
        pw = box.w - 48                                                   # a picture of the current frame and the range that will be rendered
        if "thumb" not in d:
            ph = int(min(170, pw * self.ah / self.aw))
            pw2 = int(ph * self.aw / self.ah)
            d["thumb"] = pygame.transform.smoothscale(self.render_surface(self.frame), (max(2, pw2), max(2, ph)))
        th = d["thumb"]
        tr = th.get_rect(midtop=(box.centerx, y))
        # [KK] ciemna ramka podglądu klatki z motywu
        self.rrect(tr.inflate(8, 8), COLOR_HEAD, 8)
        self.screen.blit(th, tr)
        y = tr.bottom + 14
        lo, hi = (1, self.total) if d["range"] == 0 else ((self.work_in or 1), (self.work_out or self.total))
        track = pygame.Rect(x, y, pw, 20)
        # [KK] pasek zakresu z motywu
        self.rrect(track, COLOR_BTN, 6)
        a_ = track.x + int(track.w * (lo - 1) / max(1, self.total))
        b_ = track.x + int(track.w * hi / max(1, self.total))
        self.rrect((a_, track.y, max(6, b_ - a_), track.h), COLOR_ACCENT_L, 6)
        px_ = track.x + int(track.w * (self.frame - 0.5) / max(1, self.total))
        pygame.draw.line(self.screen, (255, 255, 255), (px_, track.y - 3), (px_, track.bottom + 3), 2)
        n_ = hi - lo + 1
        self.txt(f"{'Whole timeline' if d['range'] == 0 else 'Work area'}: frames {lo} - {hi}  ({n_} frames, {n_ / self.fps:.1f} s)", x, track.bottom + 8, self.f11, COLOR_MUTED)
        self.button((box.right - 24 - 120, box.bottom - 24 - 36, 120, 36), "Render", self.run_render, color=COLOR_ACCENT_L, radius=18, font=self.fb)
        self.button((box.right - 24 - 120 - 112, box.bottom - 24 - 36, 100, 36), "Cancel", lambda mx, my: setattr(self, "render_dlg", None), radius=18)

    def draw_render_progress(self):
        if not self.rend_prog:
            return
        i, n = self.rend_prog
        ov = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 170))
        self.screen.blit(ov, (0, 0))
        box = pygame.Rect(0, 0, 400, 120)
        box.center = (self.W // 2, self.H // 2)
        # [KK] ujednolicona ramka i tło paska postępu renderowania
        self.popup_frame(box, radius=16)
        self.txt(f"Rendering frame {i + 1} / {n}", box.centerx, box.y + 32, self.fb2, center=True)
        bar = pygame.Rect(box.x + 24, box.y + 64, box.w - 48, 12)
        # [KK] tło paska postępu z motywu
        self.rrect(bar, COLOR_BTN, 6)
        self.rrect((bar.x, bar.y, int(bar.w * (i + 1) / n), bar.h), COLOR_ACCENT_L, 6)


    PREF_SECTIONS = ["General", "Interface", "Labels", "Tools", "Preview", "Onion Skin"]

    def draw_prefs(self):
        if not self.prefs_open:
            return
        box = pygame.Rect(0, 0, 820, min(640, self.H - 24))
        box.center = (self.W // 2, self.H // 2)
        if not self.picker:
            self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "prefs_open", False))
                    # [KK] spójne tło okna dialogowego z palety motywu (zamiast sztywnego RGB)
        self.popup_frame(box, radius=16)
        self.hit(box, lambda mx, my: None)

        
                # [KK] lewy pasek zakładek: lekko jaśniejszy niż tło viewera, żeby krawędź nie ginęła
        nav = pygame.Rect(box.x, box.y, 196, box.h)
        pygame.draw.rect(self.screen, (31, 31, 33), nav, border_top_left_radius=16, border_bottom_left_radius=16)
        pygame.draw.line(self.screen, COLOR_LINE, (nav.right, nav.y + 8), (nav.right, nav.bottom - 8), 1)
        
        # [KK] ramka Search rysujemy PO self.field, bo self.field maluje własne wypełnienie na wierzchu
        self.txt("Search", nav.x + 24, nav.bottom - 90, self.f11, COLOR_MUTED)
        q_rect = pygame.Rect(nav.x + 16, nav.bottom - 64, nav.w - 32, 32)
        self.field(q_rect, self.pref_q, lambda s: setattr(self, "pref_q", s), "pref_q",
                   hint="Filter the sections", field_color=COLOR_FIELD)
        self.rrect(q_rect, (76, 76, 84), 16, 1)
        # [KK] obwódka całego okna Preferences na sam koniec, żeby ładnie odcinała się od tła
        self.rrect(box, (74, 74, 80), 16, 1)


        self.button((box.right - 24 - 100, box.bottom - 24 - 36, 100, 36), "Close",
                    lambda mx, my: setattr(self, "prefs_open", False), color=COLOR_ACCENT_L, radius=18, font=self.fb)
        area = pygame.Rect(nav.right + 8, box.y + 8, box.w - nav.w - 16, box.h - 16 - 60)
        pc = self.push_clip(area)
        x0, y0, w0 = nav.right + 28, box.y + 24, box.w - nav.w - 56
        sec = self.prefs_tab if self.prefs_tab in self.PREF_SECTIONS else "General"
        self.txt(sec, x0, y0, self.f20)
        y0 += 40
        handler = getattr(self, "pref_" + sec.lower().replace(" ", "_"), None)
        if callable(handler):
            handler(x0, y0, w0, area)
        self.pop_clip(pc)

    def pref_general(self, x, y, w, box):
        self.checkbox(x, y + 4, self.autosave["on"], lambda mx, my: (self.autosave.__setitem__("on", not self.autosave["on"]), self.save_prefs()), "Autosave the project")
        self.txt("Autosave every", x + 28, y + 4)
        self.field((x + 160, y - 2, 56, 28), self.autosave["min"], lambda v: (self.autosave.__setitem__("min", int(clamp(v, 1, 120))), self.save_prefs()),
                   "autosave_min", numeric=True, center=True, hint="Minutes between autosaves")
        self.txt("min", x + 224, y + 4, self.f11, COLOR_MUTED)
        self.button((x, y + 52, 140, 32), "Clean cache", self.clean_cache, hint="Forget cached images, thumbnails and cursors (rebuilt when needed)")

    def pref_interface(self, x, y, w, box):
        self.txt("Theme", x, y + 8)
        for i, tn in enumerate(THEMES):
            self.button((x + 70 + i * 86, y, 80, 30), tn, lambda mx, my, tn=tn: self.set_theme(tn), active=self.theme == tn, font=self.f11, hint="Interface theme")

    def pref_labels(self, x, y, w, box):
        sc = getattr(self, "_pref_lab_scroll", 0)
        cur_y = y - sc
        self.txt("Label colours and names:", x, cur_y - 4, self.fb)
        cur_y += 24
        col_w = max(210, (w - 16) // 2)
        for i, (name, c) in enumerate(self.label_list):
            lx, ly = x + (i % 2) * (col_w + 16), cur_y + (i // 2) * 34
            sw = pygame.Rect(lx, ly, 28, 26)
            self.rrect(sw, c, 13)
            self.rrect(sw, COLOR_LINE, 13, 1)
            if self.hovering(sw):
                self.hover_hint = "Click to change this label colour"
            self.hit(sw, lambda mx, my, i=i: self.open_picker(f"lab:{i}", (box.right + 8, box.y)))
            self.field((lx + 36, ly, col_w - 44, 26), name, lambda s, i=i: self.set_label_name(i, s), f"labname_{i}")
        rows_lab = (len(self.label_list) + 1) // 2
        cur_y += rows_lab * 34 + 8
        self.button((x, cur_y, 130, 30), "Reset Labels", self.reset_labels, font=self.f11)
        cur_y += 42
        self.txt("Element types use these labels (click to cycle):", x, cur_y, self.fb)
        cur_y += 28
        for j, (key, name) in enumerate(LABEL_NAMES.items()):
            lx, ly = x + (j % 2) * (col_w + 16), cur_y + (j // 2) * 34
            self.txt(name, lx, ly + 6, self.f11)
            idx = self.type_label[key]
            b = self.button((lx + 104, ly, col_w - 112, 26), "", lambda mx, my, k=key: self.cycle_type_label(k), radius=13)
            pygame.draw.circle(self.screen, self.label_list[idx][1], (b.x + 14, b.centery), 6)
            self.txt(self.label_list[idx][0], b.x + 28, b.y + 5, self.f11)
        content_h = (cur_y + ((len(LABEL_NAMES) + 1) // 2) * 34 + 16) - (y - sc)
        max_sc = max(0, content_h - (box.bottom - y))
        self._pref_lab_scroll = int(clamp(sc, 0, max_sc))
        if self.hovering(box):
            self.hover_hint = "Scroll to see all label colours and element defaults"

    def pref_tools(self, x, y, w, box):
        self.txt("All tools (drag & drop toolbox building is coming):", x, y - 6, self.f11, COLOR_MUTED)
        y += 24
        for i, tid in enumerate(TOOL_INFO):
            cell = pygame.Rect(x + (i % 6) * 88, y + (i // 6) * 84, 80, 76)
            self.rrect(cell, COLOR_BTN if not self.hovering(cell) else COLOR_HOVER, 12)
            ic = load_icon_state(tid, 30, "default")[0]
            ir = pygame.Rect(0, 0, 30, 30)
            ir.center = (cell.centerx, cell.y + 26)
            if ic:
                self.screen.blit(ic, ir)
            else:
                draw_tool_icon(self.screen, tid, ir, (235, 235, 235))
            pcl = self.push_clip(cell)
            self.txt(TOOL_INFO[tid][0], cell.centerx, cell.bottom - 16, self.f11, COLOR_MUTED, center=True)
            self.pop_clip(pcl)
            if self.hovering(cell):
                self.hover_hint = TOOL_INFO[tid][2]

    def pref_preview(self, x, y, w, box):
        self.checkbox(x, y + 4, self.loop, lambda mx, my: self.toggle_loop(), "Loop playback")
        self.txt("Loop playback", x + 28, y + 4)
        self.txt("More preview options (cache, frame skipping) will live here.", x, y + 44, self.f11, COLOR_MUTED)

    def pref_onion_skin(self, x, y, w, box):
        for i, (key, n) in enumerate((("before", "Previous frames"), ("after", "Next frames"))):
            self.txt(n, x, y + i * 44 + 8)
            self.field((x + 150, y + i * 44, 64, 32), self.onion[key], lambda v, key=key: self.onion.__setitem__(key, int(clamp(v, 0, 12))),
                       f"onion_{key}", numeric=True, center=True, hint="How many frames are shown")
        self.txt("Turn onion skin on with the icon above the viewport (right-click it for quick counts).", x, y + 100, self.f11, COLOR_MUTED)

    def run_menu(self, fn):
        self.menu_open = None
        fn()
