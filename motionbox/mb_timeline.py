"""Motion Box - timeline (layers, keyframes, ease handles, zoom/pan, scrollbars) and the bottom bar."""
import pygame
import colorsys

from mb_core import *              # noqa

RH = 24
LCW = 240
EXTRA = 24


def label_state_colors(rgb, active: bool):
    r, g, b = [c / 255.0 for c in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)

    if active:
        s_out = max(0.0, s * 0.78)
        v_out = max(0.22, min(0.92, v * 0.88))
    else:
        s_out = max(0.0, s * 0.36)
        v_out = max(0.20 if g > r and g > b else 0.16, v * 0.48)

    ro, go, bo = colorsys.hsv_to_rgb(h, s_out, v_out)
    return (int(ro * 255), int(go * 255), int(bo * 255))


class TimelineMixin:
    def has_key_at_playhead(self):
        return any(f == self.frame for o in self.sel for keys in o.keys.values() for f in keys)

    def toggle_collapse_layers(self, *args):
        parents = [o for o in self.objs if any(c.parent is o for c in self.objs)]
        collapse = not bool(parents) or not all(o.collapsed for o in parents)
        for obj in parents:
            obj.collapsed = collapse
            
    # [KK] helpery do uspokojonych kolorów etykiet na warstwach (bez wypalania napisów)
    @staticmethod
    def _mix_rgb(a, b, t):
        t = max(0.0, min(1.0, float(t)))
        return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))

    def layer_tint(self, lc, selected=False, hovered=False):
        if selected:
            base = self._mix_rgb(lc, (34, 38, 46), 0.36)
            return self._mix_rgb(base, (225, 232, 242), 0.10) if hovered else base
        calm = self._mix_rgb((66, 70, 76), lc, 0.38)
        return self._mix_rgb(calm, (215, 222, 232), 0.12) if hovered else calm


    def clear_timeline_search(self, mx=0, my=0):
        self.tl_query = ""
        self.edit = None
        self.focus_area = "timeline"

    def draw_layer_type_icon(self, o, rect):
        """Compact glyphs identify layers by their actual type."""
        cx, cy = rect.center
        col, d = (175, 178, 187), pygame.draw
        names = {"bone": "layer_bone", "vlayer": "layer_drawing", "rlayer": "layer_raster",
                 "image": "layer_image", "null": "layer_null", "peg": "layer_peg",
                 "ctrl": "layer_controller", "ctrl_rot": "layer_controller", "ctrl_posrot": "layer_controller",
                 "pill": "layer_joystick", "rsquare": "layer_joystick"}
        if o.kind == "comp":
            d.rect(self.screen, col, (cx - 7, cy - 6, 12, 12), 1, border_radius=2)
            d.rect(self.screen, col, (cx - 3, cy - 2, 10, 10), 1, border_radius=2)
            d.line(self.screen, col, (cx - 1, cy + 1), (cx + 4, cy + 1), 1)
            d.line(self.screen, col, (cx - 1, cy + 4), (cx + 4, cy + 4), 1)
            return
        if draw_ui_icon(self.screen, names.get(o.kind, "layer_layer"), rect, col):
            return
        if o.kind == "bone":
            d.line(self.screen, col, (cx - 5, cy + 4), (cx + 5, cy - 4), 2)
            d.circle(self.screen, col, (cx - 5, cy + 4), 3, 1)
            d.circle(self.screen, col, (cx + 5, cy - 4), 3, 1)
        elif o.kind in ("vlayer", "rlayer", "image"):
            d.rect(self.screen, col, (cx - 7, cy - 6, 14, 12), 1, border_radius=2)
            d.circle(self.screen, col, (cx + 3, cy - 3), 1)
            d.lines(self.screen, col, False, [(cx - 5, cy + 4), (cx - 1, cy), (cx + 1, cy + 2), (cx + 4, cy - 1), (cx + 6, cy + 4)], 1)
        elif o.kind in ("null", "peg"):
            d.rect(self.screen, col, (cx - 6, cy - 6, 12, 12), 1, border_radius=3)
            d.rect(self.screen, col, (cx - 2, cy - 2, 4, 4), 1, border_radius=1)
        elif o.kind.startswith("ctrl"):
            d.circle(self.screen, col, (cx, cy), 6, 1)
            d.circle(self.screen, col, (cx, cy), 2)
        elif o.kind in ("pill", "rsquare"):
            d.rect(self.screen, col, (cx - 7, cy - 5, 14, 10), 1, border_radius=4)
            d.circle(self.screen, col, (cx, cy), 2)
        else:
            d.rect(self.screen, col, (cx - 6, cy - 6, 12, 12), 1, border_radius=2)

    def obj_depth(self, o):
        d, p = 0, o.parent
        while p in self.objs and d < 20:
            d, p = d + 1, p.parent
        return d

    def tl_rows(self):
        """A tree: every layer is followed by the layers parented to it (a drawing under its peg, a peg under its bone ...)."""
        rows, seen, done = [], set(), set()
        if self.tl_query_eff().strip() or self.tl_type != "All":             # searching: just the layers that match, one under the other
            for o in self.objs:
                if self.tl_match(o):
                    rows.append(("o", o, None))
                    if o.expanded:
                        rows.extend(("p", o, p) for p in PROPS if not (p == "y" and not o.sep_xy) and (o.u_props is None or p in o.u_props) and (not o.u_mode or o.keys[p] or p in o.expr or (p == "x" and not o.sep_xy and o.keys["y"])))
            return rows

        def walk(o):
            if id(o) in done:
                return
            done.add(id(o))
            if o.fold_id is not None:                       # folded layers collapse into one bar
                if o.fold_id not in seen:
                    seen.add(o.fold_id)
                    rows.append(("f", o, o.fold_id))
            else:
                rows.append(("o", o, None))
                if o.expanded:                               # the arrow shows its properties and, below them, the layers parented to it
                    rows.extend(("p", o, p) for p in PROPS if not (p == "y" and not o.sep_xy) and (o.u_props is None or p in o.u_props) and (not o.u_mode or o.keys[p] or p in o.expr or (p == "x" and not o.sep_xy and o.keys["y"])))
            if not o.collapsed:                             # the fold icon next to the name hides the children
                for c in self.objs:
                    if c.parent is o and not free(c):
                        walk(c)
        free = self.is_controller                             # controllers and joysticks / sliders stand alone
        for o in self.objs:                                  # controllers and joysticks first, always at the top
            if free(o):
                walk(o)
        for o in self.objs:
            if o.parent is None or o.parent not in self.objs:
                walk(o)
        for o in self.objs:                                  # safety net
            if id(o) not in done and o.parent in self.objs and o.parent.collapsed:
                continue                                      # hidden inside a folded parent
            walk(o)
        return rows

    def toggle_prop_key_at(self, o, p, f):
        if f in o.keys[p]:
            del o.keys[p][f]
        else:
            o.keys[p][f] = o.value(p, f)

    def set_ease(self, o, a, e):
        o.ease[a] = tuple(e)

    def open_ease_menu(self, o, a, pos):
        self.ctx = {"pos": pos, "items": [(n, lambda e=e: self.set_ease(o, a, e)) for n, e in EASE_PRESETS]}

    def draw_ctx(self):
        c = self.ctx
        if not c:
            return
        items = c["items"]
        font_ctx = getattr(self, "f12", None) or getattr(self, "f11", None)
        longest = max((font_ctx.size(str(it[0]))[0] + (56 if len(it) > 2 and it[2] else 32) for it in items), default=160)
        menu_w = max(int(c.get("w", 208)), int(longest))
        box = pygame.Rect(c["pos"][0], c["pos"][1], menu_w, len(items) * int(c.get("row_h", 24)) + 8)
        box.x, box.y = min(box.x, self.W - box.w - 8), min(box.y, self.H - box.h - 8)
        self.hit((0, 0, self.W, self.H), lambda mx, my: setattr(self, "ctx", None), (1, 2, 3))
        self.popup_frame(box)
        self.hit(box, lambda mx, my: None, (1, 2, 3))
        for i, it in enumerate(items):
            label, fn = it[0], it[1]
            row_h = int(c.get("row_h", 24))
            rc = pygame.Rect(box.x + 4, box.y + 4 + i * row_h, box.w - 8, row_h)
            selected = len(it) > 3 and bool(it[3])
            if selected:
                self.rrect(rc, COLOR_ACCENT, 8)
            elif self.hovering(rc):
                self.rrect(rc, COLOR_HOVER, 8)
            if len(it) > 2 and it[2]:
                pygame.draw.circle(self.screen, it[2], (rc.x + 14, rc.centery), 6)
                self.txt(label, rc.x + 28, rc.y + 5)
            else:
                self.txt(label, rc.x + 12, rc.y + 5)
            self.hit(rc, lambda mx, my, fn=fn: self.run_ctx(fn))

    def run_ctx(self, fn):
        self.ctx = None
        fn()

    def ease_drag(self, o, a, which, xa, xb):
        L = max(1.0, xb - xa)

        def start(mx, my):
            def upd(mx, my):
                e = list(o.ease.get(a, DEFAULT_EASE))
                if which == 0:
                    e[0] = clamp((mx - xa) / L, 0, 0.9)
                else:
                    e[1] = clamp((xb - mx) / L, 0, 0.9)
                e[2] = False
                o.ease[a] = tuple(e)
            return upd
        return start

    # ---- layer / keyframe interaction helpers
    def layer_time_drag(self, o, mx0, frame_at):
        if o not in self.sel:
            self.select(o)
        self.goto(frame_at(mx0))
        cw = max(1.0, self.tl_cw)
        i0, e0 = o.t_in, o.t_out or self.total
        keys0 = {p: dict(o.keys[p]) for p in PROPS}
        ease0, ph0, tout0 = dict(o.ease), list(o.phases), o.t_out
        pm0 = dict(o.pmap)
        last = [0]

        def drag(mx, my):
            d = int(round((mx - mx0) / cw))
            d = max(1 - i0, min(self.total - e0, d))               # the layer stays inside the scene
            if d == last[0]:
                return
            last[0] = d
            o.t_in, o.t_out = i0 + d, (tout0 if d == 0 else e0 + d)
            o.keys = {p: {max(1, f + d): v for f, v in keys0[p].items()} for p in PROPS}      # keyframes travel with the layer
            o.ease = {max(1, f + d): e for f, e in ease0.items()}
            o.phases = [max(1, f + d) for f in ph0]
            o.pmap = {max(1, f + d): pm0[f] for f in ph0 if f in pm0}             # the markers travel with the layer, the drawings stay in the Level Strip
        return drag

    def marker_click(self, m):
        now = pygame.time.get_ticks()
        if getattr(self, "_mk_last", (None, 0))[0] is m and now - self._mk_last[1] < 400:
            self.marker_dlg = m
        self._mk_last = (m, now)
        self.goto(m["f"])

    def layer_press(self, o, my0, y0):
        # Shift selection follows the layer rows currently displayed, including filters and nesting.
        row_order = [row[1] for row in self.tl_rows() if row[0] == "o"]
        self.layer_click(o, order=row_order)
        self.layer_double_click(o)
        moved = [False]
        self.autoscroll = "tl"

        def drag(mx, my):                                   # drag a layer name up / down; a line shows where it will land
            if abs(my - my0) < 6 and not moved[0]:
                return
            moved[0] = True
            rws = self.tl_rows()
            if not rws:
                return
            rel = my - y0 + self.tl_vy
            idx = int(clamp(rel // RH, 0, len(rws) - 1))
            frac = (rel % RH) / RH
            tgt = rws[idx]
            grp = [x for x in self.objs if x in self.sel] if o in self.sel else [o]
            anc, p = [], tgt[1]
            while p is not None:
                anc.append(p)
                p = p.parent
            if 0.25 < frac < 0.75 and tgt[0] == "o" and not any(x in anc for x in grp):
                self.parent_drop, self.reorder = (tgt[1], y0 + idx * RH - int(self.tl_vy)), None       # the whole row lights up: drop = child of it
                return
            self.parent_drop = None
            lower = frac > 0.5
            self.reorder = (o, self.objs.index(tgt[1]) + (1 if lower else 0), y0 + idx * RH - int(self.tl_vy) + (RH if lower else 0))

        def end():
            r, self.reorder = self.reorder, None
            pd, self.parent_drop = self.parent_drop, None
            if moved[0] and self.lib_target(pygame.mouse.get_pos()):            # dropped into the Library panel: saved there
                self.lib_save_objs([x for x in self.objs if x in self.sel] if o in self.sel else [o])
                return
            if pd and moved[0]:
                group = [x for x in self.objs if x in self.sel] if o in self.sel else [o]
                n = 0
                for x in group:
                    if x is not pd[0] and self.link(x, pd[0], quiet=True) is not False:
                        n += 1
                pd[0].collapsed = False
                self.msg(f"{n} layer(s) are now children of {pd[0].name}")
                return
            if r and moved[0]:
                src, ti, _ = r
                group = [x for x in self.objs if x in self.sel] if src in self.sel else [src]      # all selected layers move together
                ti -= sum(1 for x in group if self.objs.index(x) < ti)
                for x in group:
                    self.objs.remove(x)
                self.objs[ti:ti] = group
                ordered = [row[1] for row in self.tl_rows() if row[0] == "o"]
                ordered.extend(x for x in self.objs if x not in ordered)
                for number, layer in enumerate(ordered, 1):
                    layer.layer_num = number
        self.drag_end = end
        return drag

    def label_menu(self, o, pos):
        tg = lambda: (self.sel if o in self.sel else [o])         # noqa  (applies to every selected layer)
        current = self.label_color(o)
        items = [("Select layers with this label", lambda: setattr(self, "sel", [t for t in self.objs if self.label_color(t) == current])),
                 ("Use type colour", lambda: [setattr(t, "label", None) for t in tg()], self.labels[self.label_key(o)], current == self.labels[self.label_key(o)])]
        items += [(n, (lambda c=tuple(c): [setattr(t, "label", c) for t in tg()]), tuple(c), tuple(c) == tuple(current)) for n, c in self.label_list]
        self.ctx = {"pos": pos, "items": items}

    def _pw_clear(self):
        self._pw = None
        self._pw_rects = {}

    def toggle_expr(self, o, p):
            self.begin_edit(f'tlexpr_{o.name}_{p}', 'value', lambda s, o=o, p=p: self.set_expr(o, p, s))
    def _pw_ensure(self):
        if not hasattr(self, "_pw"):
            self._pw = None
        if not hasattr(self, "_pw_rects"):
            self._pw_rects = {}

    def _pw_start(self, target_obj, prop, pos):
        self._pw_ensure()
        self._pw = {
            "target": target_obj,
            "prop": prop,
            "start": pos,
            "cur": pos,
            "hover_src": None,
        }

    def _pw_find_source_at(self, mx, my, exclude=None):
        rows = getattr(self, "_last_tl_rows", None) or []
        for kind, o, _extra in rows:
            if kind != "o" or o is exclude:
                continue
            rc = getattr(o, "_tl_row_rect", None)
            if rc and rc.collidepoint(mx, my):
                return o
        return None

    def _pw_motion(self, mx, my):
        self._pw_ensure()
        if not self._pw:
            return False
        self._pw["cur"] = (mx, my)
        self._pw["hover_src"] = self._pw_find_source_at(mx, my, exclude=self._pw["target"])
        return True

    def _pw_release(self, mx, my):
        self._pw_ensure()
        st = self._pw
        if not st:
            return False
        self._pw = None
        src = st["hover_src"] or self._pw_find_source_at(mx, my, exclude=st["target"])
        if src is not None and src is not st["target"]:
            self._pw_apply_link(st["target"], st["prop"], src)
        return True



    def _pw_apply_link(self, target, prop, src, src_prop=None):
        if isinstance(src, tuple):
            src = src[1] if len(src) > 1 else src[0]
        if target is None or src is None or src is target:
            return
        if not isinstance(getattr(target, "expr", None), dict):
            target.expr = {}
        objs = getattr(self, "objs", None) or getattr(self, "layers", None) or []
        if _pw_creates_link_cycle(target, src, objs):
            if hasattr(self, "msg"):
                self.msg(f"Cykl zablokowany: {getattr(target, 'name', target)} <-> {getattr(src, 'name', src)}")
            return
        src_name = getattr(src, "name", str(src))
        if src_prop:
            target.expr[prop] = f'layer({src_name!r}).{src_prop}'
            if hasattr(self, "expr_bad"):
                self.expr_bad.discard((target.name, prop))
            if hasattr(self, "msg"):
                self.msg(f'Pick-whip: {target.name}.{prop} <- {src_name}.{src_prop}')
        else:
            if prop in ("pos", "position") and hasattr(target, "parent"):
                target.parent = src
            if hasattr(self, "apply_controller_link"):
                self.apply_controller_link(target, prop, src)
            if prop in ('x', 'y', 'pos', 'position'):
                expr_src = f'layer({src_name!r}).x' if prop in ('x', 'pos', 'position') else f'layer({src_name!r}).y'
            elif prop in ('rot', 'rotation'):
                expr_src = f'layer({src_name!r}).rot'
            elif prop in ('sc', 'scale'):
                expr_src = f'layer({src_name!r}).sc'
            else:
                expr_src = f'layer({src_name!r}).{src_prop or prop}'
            target.expr[prop] = expr_src
            if hasattr(self, "expr_bad"):
                self.expr_bad.discard((target.name, prop))
            if hasattr(self, "msg"):
                self.msg(f'Pick-whip: {target.name}.{prop} <- {src_name}')
        if hasattr(self, "sel"):
            self.sel = [target]








    def runs_of(self, frames):
        fs = sorted(frames)
        out = []
        if not fs:
            return out
        a, b = fs[0], fs[0]
        for f in fs[1:]:
            if f == b + 1:
                b = f
            else:
                out.append((a, b))
                a = b = f
        out.append((a, b))
        return out

    def work_drag(self, side):
        def drag(mx, my):
            f = self.tl_frame_at(mx)
            if side == "in":
                self.work_in = int(clamp(f, 1, (self.work_out or self.total)))
            else:
                self.work_out = int(clamp(f, (self.work_in or 1), self.total))
        return drag

    def tl_divider(self, mx):
        l0 = self.tl_lcw

        def drag(mx2, my2):
            self.tl_lcw = int(clamp(l0 + mx2 - mx, 150, 560))
            self.tl_lcw_manual = True
        return drag

    def fr_press(self, ri, mx, my, y0, frame_at):
        """Frames of a drawing layer. Click = one frame, drag = a rectangle, Shift + click = everything from the first clicked frame,
        Ctrl + click = add single frames. Dragging a selected frame moves the selection, Alt + drag moves the layer."""
        rows = self.tl_rows()
        f0 = frame_at(mx)
        o0 = rows[ri][1] if ri < len(rows) else None
        mods = pygame.key.get_mods()
        shift, ctrl = bool(mods & pygame.KMOD_SHIFT), bool(mods & pygame.KMOD_CTRL)
        if mods & pygame.KMOD_ALT and o0 is not None:                                  # Alt + drag: move the whole layer in time
            return self.layer_time_drag(o0, mx, frame_at)
        if o0 is not None and o0.kind == "vlayer":                                     # the layer's Level Strip shows up, the playhead follows
            self.sel, self.active_layer = [o0], o0
            if self.frame != f0:
                self.goto(f0)
        if o0 is not None and (id(o0), f0) in self.fr_sel and not shift and not ctrl:  # drag the selected frames
            moved = [0]

            def move(mx, my):
                moved[0] = frame_at(mx) - f0

            def end_move():
                self.fr_move(moved[0])
            self.drag_end = end_move
            return move
        if shift and self.fr_anchor is not None:
            a_ri, a_f = self.fr_anchor
        else:
            a_ri, a_f = ri, f0
            self.fr_anchor = (ri, f0)
        base = set(self.fr_sel) if ctrl else set()
        self.fr_sel = set(base)

        def sel(mx, my, press=False):
            f1 = frame_at(mx)
            r1 = ri if press else int(clamp((my - y0 + self.tl_vy) // RH, 0, len(rows) - 1))
            a, b = sorted((a_f, f1))
            ra, rb = sorted((a_ri, r1))
            new = set(base)
            for k in range(ra, rb + 1):
                kind_, ob, _ = rows[k]
                if kind_ == "o" and ob.kind == "vlayer":
                    for f in range(a, b + 1):
                        if ob.t_in <= f <= (ob.t_out or self.total):
                            new.add((id(ob), f))
            if new != self.fr_sel:
                self.fr_sel = new
                self.msg(f"{len(new)} frame(s) selected" if new else "No frames selected")
        sel(mx, my, True)
        return sel

    def ripple(self, L, at, delta):
        """Move everything that starts at frame `at` or later by `delta` frames (positive = later); a negative delta closes a gap."""
        if not delta:
            return
        cur = L.phase_key(at)
        if delta < 0:
            for f in [f for f in L.phases if at + delta <= f < at]:
                L.phases.remove(f)
                L.pmap.pop(f, None)
        moved = {f: L.pmap[f] for f in L.phases if f >= at}
        for f in moved:
            L.phases.remove(f)
            L.pmap.pop(f, None)
        for f, did in moved.items():
            if 1 <= f + delta <= self.total:
                L.phases.append(f + delta)
                L.pmap[f + delta] = did
        L.phases.sort()
        if delta < 0 and at + delta >= 1 and L.phase_key(at + delta) != cur:
            L.expose(at + delta, cur)
        L.normalize()

    def fr_extend(self, L, a, b, side, frame_at):
        """The yellow edges of selected frames: drag to make the drawings longer or shorter - on every selected layer at once.
        Everything after them moves along; with Ctrl nothing else moves (the neighbours are overwritten)."""
        groups = self.fr_runs()
        if not any(Lx is L and (a, b) in rs for Lx, rs in groups):
            groups = [(L, [(a, b)])]
        snaps = [(Lx, list(Lx.phases), dict(Lx.pmap)) for Lx, _ in groups]
        info = [(Lx, ra, rb, Lx.phase_key(rb), Lx.phase_key(ra)) for Lx, rs in groups for ra, rb in rs]

        def drag(mx, my):
            for Lx, ph, pm in snaps:
                Lx.phases[:] = ph
                Lx.pmap.clear()
                Lx.pmap.update(pm)
            f = frame_at(mx)
            ctrl = bool(pygame.key.get_mods() & pygame.KMOD_CTRL)
            n = (f - b) if side == "right" else (a - f)
            shift, new = {}, set()
            for Lx, ra, rb, did_r, did_l in sorted(info, key=lambda t: (id(t[0]), t[1])):
                sh = shift.get(id(Lx), 0)                                  # earlier runs of this layer pushed this one
                A, B = ra + sh, rb + sh
                na, nb = A, B
                if side == "right":
                    if n > 0:
                        if not ctrl:
                            self.ripple(Lx, B + 1, n)
                        self.expose_range(Lx, B + 1, B + n, did_r)
                    elif n < 0:
                        if ctrl:
                            self.expose_range(Lx, B + n + 1, B, -1)
                        else:
                            self.ripple(Lx, B + 1, n)
                    nb = max(A, B + n)
                    if not ctrl:
                        shift[id(Lx)] = sh + n
                else:
                    if n > 0:
                        self.expose_range(Lx, A - n, A - 1, did_l)
                        na = max(1, A - n)
                    elif n < 0:
                        self.expose_range(Lx, A, A - n - 1, -1)
                        na = min(B, A - n)
                new |= {(id(Lx), q) for q in range(na, nb + 1)}
            self.fr_sel = new
        return drag

    # ---- Time Stretch / Repeat / Reverse on the selected frames
    def time_op(self, kind):
        runs = self.fr_runs()
        if not runs:
            self.msg("Select frames of a drawing layer first")
            return
        if kind == "reverse":
            for L, rs in runs:
                for a, b in rs:
                    seq = [L.phase_key(f) for f in range(a, b + 1)][::-1]
                    for i, did in enumerate(seq):
                        self.expose_range(L, a + i, a + i, did)
            self.msg("Selected frames reversed")
            return
        n = sum(b - a + 1 for _, rs in runs for a, b in rs[:1])
        self.tdlg = {"kind": kind, "new": n, "times": 2, "until": 0, "n": n}

    def time_apply(self):
        d = self.tdlg
        self.tdlg = None
        if not d:
            return
        out = set()
        for L, rs in self.fr_runs():
            for a, b in reversed(rs):
                old = b - a + 1
                seq = [L.phase_key(f) for f in range(a, b + 1)]
                if d["kind"] == "stretch":
                    new = int(max(1, d["new"]))
                    self.ripple(L, b + 1, new - old)
                    for i in range(new):
                        self.expose_range(L, a + i, a + i, seq[min(old - 1, int(i * old / new))])
                    out |= {(id(L), q) for q in range(a, min(self.total, a + new - 1) + 1)}
                else:
                    end = int(d["until"]) if d["until"] > 0 else b + old * int(max(1, d["times"]))
                    end = int(clamp(end, b + 1, self.total))
                    for k in range(b + 1, end + 1):
                        self.expose_range(L, k, k, seq[(k - b - 1) % old])
                    out |= {(id(L), q) for q in range(a, end + 1)}
        self.fr_sel = out
        self.msg(("Time stretched" if d["kind"] == "stretch" else "Repeated") + f": {len(out)} frame(s) selected")

    def fill_empty(self, L):
        """Empty cells up to the playhead get the drawing that came before them."""
        last, n = None, 0
        for f in range(1, int(self.frame) + 1):
            k = L.phase_key(f)
            if k >= 0:
                last = k
            elif last is not None:
                self.expose_range(L, f, f, last)
                n += 1
        self.msg(f"{n} empty frame(s) filled" if n else "There are no empty frames before the playhead")

    def trim_drag(self, o, is_in, frame_at):
        def start(mx, my):
            if o not in self.sel:
                self.select(o)
            group = [x for x in self.sel if not x.owner] or [o]                 # several selected layers are trimmed together
            edge = lambda x: x.t_in if is_in else (x.t_out or self.total)        # noqa
            base = {id(x): edge(x) for x in group}
            ref = base[id(o)]

            def upd(mx, my):
                d = frame_at(mx) - ref
                for x in group:
                    f = base[id(x)] + d
                    if is_in:
                        x.t_in = int(clamp(f, 1, x.t_out or self.total))
                    else:
                        x.t_out = None if f >= self.total else int(clamp(f, x.t_in, self.total))
            return upd
        return start

    def tl_snap(self, f):
        """Shift: the playhead (and trims) stick to keyframes, layer starts / ends and markers - like a magnet."""
        if not (pygame.key.get_mods() & pygame.KMOD_SHIFT):
            return f
        cands = {1, self.total} | {m["f"] for m in self.markers}
        for x in self.objs:
            cands |= set(x.key_frames())
            cands |= {x.t_in, x.t_out or self.total}
        thr = max(1, int(round(10 / max(1.0, self.tl_cw))))
        best = min(cands, key=lambda c: abs(c - f))
        return best if abs(best - f) <= thr else f

    def kf_press(self, item, mx0):
        if pygame.key.get_mods() & pygame.KMOD_SHIFT:
            if item in self.kf_sel:
                self.kf_sel.remove(item)
            else:
                self.kf_sel.append(item)
        elif item not in self.kf_sel:
            self.kf_sel = [item]
        if item[0] not in self.sel:
            self.sel = [item[0]]
        return self.kf_move_drag(mx0)

    def kf_move_drag(self, mx0):
        """Drag the selected keyframes along the time axis."""
        items, cw = list(self.kf_sel), max(1.0, self.tl_cw)
        objs = []
        for o, _, _ in items:
            if o not in objs:
                objs.append(o)
        orig = {id(o): ({pp: dict(o.keys[pp]) for pp in PROPS}, dict(o.ease)) for o in objs}
        last = [0]
        dup = bool(pygame.key.get_mods() & pygame.KMOD_ALT)          # Alt + drag = duplicate the keyframes

        def apply(delta):
            for o in objs:
                keys0, ease0 = orig[id(o)]
                keys = {pp: dict(keys0[pp]) for pp in PROPS}
                ease = dict(ease0)
                moved, moved_e = [], []
                for oo, p, f in items:
                    if oo is not o:
                        continue
                    for pp in (PROPS if p is None else o.props_of(p)):
                        if f in keys[pp]:
                            moved.append((pp, f, keys[pp].get(f) if dup else keys[pp].pop(f)))
                    if p is None and f in ease:
                        moved_e.append((f, ease.get(f) if dup else ease.pop(f)))
                for pp, f, v in moved:
                    keys[pp][int(clamp(f + delta, 1, self.total))] = v
                for f, e in moved_e:
                    ease[int(clamp(f + delta, 1, self.total))] = e
                o.keys, o.ease = keys, ease

        def drag(mx, my):
            last[0] = int(round((mx - mx0) / cw))
            apply(last[0])

        def end():
            self.kf_sel = [(o, p, int(clamp(f + last[0], 1, self.total))) for o, p, f in items]
        self.drag_end = end
        return drag

    def kf_menu(self, item, pos):
        if item not in self.kf_sel:
            self.kf_sel = [item]
        o = item[0]
        items = [("Copy Keyframe(s)  (Ctrl+C)", self.kf_copy), ("Delete Keyframe(s)", self.delete_keys)]
        if self.kf_clip:
            items.insert(1, ("Paste Keyframes at playhead  (Ctrl+V)", self.kf_paste))
        if len(self.kf_sel) >= 2:
            items.append(("Reverse Order in Time", self.reverse_keys))
        items.append(("Select All on this Layer", lambda: setattr(self, "kf_sel", [(o, None, f) for f in o.key_frames()])))
        self.ctx = {"pos": pos, "items": items}

    def cell_menu(self, o, p, f, pos):
        self.select(o)
        items = [(f"Add Keyframe at frame {f}", lambda: self.add_key_at(o, p, f))]
        if o.kind == "vlayer":
            items.append(("Fill in empty cells (up to the playhead)", lambda: self.fill_empty(o)))
            if self.fr_sel:
                items += [("Make holes in the selected frames  (Del)", self.fr_delete), ("Empty the drawings of the selected frames  (Shift+Del)", self.fr_clear_drawings),
                          ("Next drawing in the selected frames  (W)", lambda: self.fr_shift(1)), ("Previous drawing in the selected frames  (Q)", lambda: self.fr_shift(-1))]
        if self.kf_clip:
            items.append((f"Paste Keyframes at frame {f}", lambda: (self.goto(f), self.kf_paste())))
        self.ctx = {"pos": pos, "items": items}

    def draw_timeline(self):
        tl = self.r_tl
        LCW = self.tl_lcw

                                                       # the divider between the names and the frames can be dragged
        required = max(360, max([self.f12.size(o.name)[0] + 196 + 12 * min(self.obj_depth(o), 5) for o in self.objs] or [0]))
        max_lcw = max(160, tl.w - 240)
        min_lcw = min(required, max_lcw)
        if not getattr(self, "tl_lcw_manual", False):
            LCW = self.tl_lcw = int(clamp(max(min_lcw, required), min_lcw, max_lcw))
        else:
            LCW = self.tl_lcw = int(clamp(max(self.tl_lcw, required), min(150, max_lcw), max_lcw))
        ry = tl.y + 34                                                  # ruler sits below the composition tabs
        self.rrect(tl, COLOR_TL, 8)
        cx0 = tl.x + 8 + LCW + 8
        area_w = max(48, tl.right - 24 - cx0)
        y0 = tl.y + 74                                                 # compact header leaves more room for layer rows
        reg = pygame.Rect(tl.x + 8, y0, tl.w - 24, max(8, tl.bottom - 8 - y0))
        rows = self.tl_rows()
        self._last_tl_rows = rows
        self._pw_ensure()
        self._pw_rects.clear()

        self.prop_rects, self.kf_rects = [], []
        fsel = {}
        for lid_, f_ in self.fr_sel:
            fsel.setdefault(lid_, set()).add(f_)
        self.tl_vmax = max(0, len(rows) * RH - reg.h)
        self.tl_vy = clamp(self.tl_vy, 0, self.tl_vmax)
        base_ = max(4.0, area_w / (self.total + EXTRA))
        if not getattr(self, "_tl_zoom_init", False):                  # the default view: frame numbers every 5, grid visible
            self.tl_zoom, self._tl_zoom_init = max(1.0, 14.0 / base_), True
        cw = base_ * self.tl_zoom
        self.tl_cw, self.tl_area, self.tl_cx0 = cw, area_w, cx0
        self.tl_max = max(0.0, cw * (self.total + EXTRA) - area_w)
        if self.playing:                                    # keep the playhead in view while playing
            ph = (self.frame - 1) * cw - self.tl_off
            if ph < 0 or ph > area_w - cw:
                self.tl_off = (self.frame - 1) * cw - area_w / 2
        self.tl_off = clamp(self.tl_off, 0, self.tl_max)
        off = self.tl_off
        cells = pygame.Rect(cx0, tl.y, area_w, tl.h)
        self.tl_cells = cells
        fx = lambda f: cx0 + (f - 1) * cw - off             # noqa
        f0 = max(1, int(off // cw) + 1)
        f1 = min(int((off + area_w) // cw) + 2, self.total + EXTRA)

        def frame_at(mx):
            return self.tl_snap(int(clamp((mx - cx0 + self.tl_off) // cw + 1, 1, self.total)))
        self.tl_frame_at = lambda mx: int(clamp((mx - cx0 + self.tl_off) // cw + 1, 1, self.total))

        def pan(mx, my):                                    # middle mouse drag = pan
            sx, sy, o0, v0 = mx, my, self.tl_off, self.tl_vy

            def d(mx, my):
                self.tl_off = clamp(o0 - (mx - sx), 0, self.tl_max)
                self.tl_vy = clamp(v0 - (my - sy), 0, self.tl_vmax)
            return d
        self.hit(tl, pan, (2,))

        self.txt("Timeline", tl.x + 14, tl.y + 8, self.fb2)
        self.tl_edges = []
        xr = pygame.Rect(tl.right - 24, tl.y + 6, 24, 24)             # X closes the timeline dock
        if self.hovering(xr):
            self.hover_hint = "Close this dock (Panels menu shows it again)"
        for a, b in (((-4, -4), (4, 4)), ((-4, 4), (4, -4))):
            pygame.draw.line(self.screen, (170, 170, 170), (xr.centerx + a[0], xr.centery + a[1]), (xr.centerx + b[0], xr.centery + b[1]), 2)
        self.hit(xr, lambda mx, my: self.toggle_dock("timeline"))

        gy = tl.y + 34                                                  # tool row below title, stretched across full LCW
        filtered = [o for o in self.objs if self.tl_match(o)]
        any_vis = any(o.visible for o in filtered)
        all_locked = bool(filtered) and all(o.locked for o in filtered if o.visible) and any_vis

        gev = pygame.Rect(tl.x + 12, gy + 2, 22, 22)
        glk = pygame.Rect(gev.right + 4, gy + 2, 22, 22)
        self.eye_icon(gev.centerx, gev.centery, (235, 235, 235) if any_vis else (112, 115, 122))
        self.lock_icon(glk.centerx, glk.centery, (235, 235, 235) if all_locked else (112, 115, 122), all_locked)

        plus = pygame.Rect(glk.right + 8, gy, 26, 26)
        hov = self.hovering(plus)
        self.rrect(plus, COLOR_ACCENT_L if hov else COLOR_BTN, 13)
        plus_col = (245, 248, 255) if hov else (225, 228, 235)
        pygame.draw.rect(self.screen, plus_col, (plus.centerx - 5, plus.centery - 1, 10, 2))
        pygame.draw.rect(self.screen, plus_col, (plus.centerx - 1, plus.centery - 5, 2, 10))
        self.hit(plus, lambda mx, my: setattr(self, "layer_dlg", True))
        if self.hovering(plus):
            self.hover_hint = "New drawing, peg or null"

        collapse = pygame.Rect(tl.x + 8 + LCW - 26, gy, 26, 26)
        tb_w = 84
        tb_ = pygame.Rect(collapse.x - 8 - tb_w, gy, tb_w, 26)
        fr_x = plus.right + 8
        fr_w = max(72, tb_.x - 8 - fr_x)
        fr_ = pygame.Rect(fr_x, gy, fr_w, 26)
        self.field(fr_, self.tl_query, lambda s: setattr(self, "tl_query", s.strip()), "tl_search",
                   hint="Type the first letters of a layer name - only the matching layers stay in the list")
        q_ = self.tl_query_eff()
        if not q_:
            ic_ = pygame.Rect(fr_.x + 6, fr_.y + 4, 18, 18)
            pygame.draw.circle(self.screen, (128, 130, 138), (ic_.x + 7, ic_.y + 7), 5, 2)
            pygame.draw.line(self.screen, (128, 130, 138), (ic_.x + 11, ic_.y + 11), (ic_.x + 15, ic_.y + 15), 2)
            if not (self.edit and self.edit.get("id") == "tl_search"):
                self.txt("Select layers", fr_.x + 28, fr_.y + 6, self.f11, (128, 130, 138))
        else:
            n_ = sum(1 for o in self.objs if self.tl_match(o))
            self.txt(f"{n_} found", fr_.right - 30, fr_.y + 6, self.f11, COLOR_MUTED, right=True)
            xr_ = pygame.Rect(fr_.right - 30, fr_.y, 28, 26)
            for a_, b_ in (((-3, -3), (3, 3)), ((-3, 3), (3, -3))):
                pygame.draw.line(self.screen, (190, 190, 190), (xr_.centerx + a_[0], xr_.centery + a_[1]), (xr_.centerx + b_[0], xr_.centery + b_[1]), 2)
            self.hit(xr_, self.clear_timeline_search)
            if self.hovering(xr_):
                self.hover_hint = "Clear the search"

        all_types = ("All", "Drawings", "Pegs", "Nulls", "Bones", "Controllers")
        menu_w = max(116, max(self.f11.size(n)[0] for n in all_types) + 36)
        self.button(tb_, {"Controllers": "Ctrl", "Drawings": "Draw"}.get(self.tl_type, self.tl_type),
                    lambda mx, my, mw=menu_w: setattr(self, "ctx", {
                        "pos": (mx, my), "w": mw,
                        "items": [(n, (lambda n=n: setattr(self, "tl_type", n)), None, self.tl_type == n) for n in all_types]
                    }),
                    radius=8, font=self.f11, hint="Show only one kind of layer (works together with the search)")
        self.caret(tb_.right - 14, tb_.centery, (205, 205, 205))

        self.rrect(collapse, COLOR_HOVER if self.hovering(collapse) else COLOR_BTN, 7)
        draw_ui_icon(self.screen, "collapse_layers", collapse.inflate(-6, -6), (210, 210, 210))
        self.hit(collapse, self.toggle_collapse_layers)
        if self.hovering(collapse):
            self.hover_hint = "Collapse / expand all child layers"

        comps = list(getattr(self, "compositions", {"Main": self.objs}))
        tx = cx0 + 4
        tab_y = tl.y + 4
        for name in comps:
            active = name == getattr(self, "active_comp", "Main")
            tab = pygame.Rect(tx, tab_y, max(68, self.f12.size(name)[0] + 30), 26)
            bg_col = COLOR_TL if active else (34, 35, 38)
            pygame.draw.rect(self.screen, bg_col, tab,
                             border_top_left_radius=8, border_top_right_radius=8)
            if active:
                pygame.draw.line(self.screen, COLOR_TL, (tab.x + 1, tab.bottom - 1), (tab.right - 2, tab.bottom - 1), 2)
            self.txt(name, tab.centerx, tab.centery, self.fb if active else self.f12,
                     COLOR_TEXT if active else COLOR_MUTED, center=True)
            self.hit(tab, lambda mx, my, n=name: self.set_active_comp(n))
            tx = tab.right + 4
        dv_ = pygame.Rect(tl.x + 8 + LCW + 1, tl.y + 30, 8, max(8, tl.h - 36))      # the movable divider between the names and the frames
        pygame.draw.line(self.screen, COLOR_ACCENT_L if self.hovering(dv_) else (54, 54, 54), (dv_.centerx, dv_.y), (dv_.centerx, dv_.bottom), 2)
        self.hit(dv_, lambda mx, my: self.tl_divider(mx))
        if self.hovering(dv_):
            self.hover_hint = "Drag to make the names column wider or narrower"
        if self.hovering(gev):
            self.hover_hint = "Show / hide all layers matching the current filter"
        if self.hovering(glk):
            self.hover_hint = "Lock / unlock visible layers matching the current filter"
        self.hit(gev, lambda mx, my: self.toggle_all("visible"))
        self.hit(glk, lambda mx, my: self.toggle_all("locked"))
        pc = self.push_clip(cells)
        min_label_px = 34
        step = 1
        for cand in (1, 2, 5, 10, 20, 25, 50, 100):
            if cw * cand >= min_label_px:
                step = cand
                break
        else:
            step = 100
        minor = 1 if step in (2, 5) else (5 if step >= 10 else 0)
        pygame.draw.line(self.screen, (52, 52, 58), (cells.x, ry + 28), (cells.right, ry + 28), 1)
        for f in range(f0, f1 + 1):
            cx = fx(f) + cw / 2
            is_major = (f == 1 or f % step == 0)
            if is_major:
                if f == 1 or abs(cx - fx(1) - cw / 2) >= min_label_px * 0.7:
                    self.txt(f, cx, ry + 13, self.f11, COLOR_MUTED if f % (step * 2) else (195, 198, 206), center=True)
                pygame.draw.line(self.screen, (96, 98, 108), (cx, ry + 21), (cx, ry + 28), 1)
            elif minor and cw >= 5 and f % minor == 0:
                pygame.draw.line(self.screen, (62, 62, 68), (cx, ry + 24), (cx, ry + 28), 1)
        if self.work_in or self.work_out:                   # work area (I / O)
            lo, hi = self.work_in or 1, min(self.work_out or self.total, self.total)
            self.rrect((fx(lo), ry + 26, (hi - lo + 1) * cw, 3), COLOR_PLAYHEAD, 1)
            for side_, edge_ in (("in", lo), ("out", hi + 1)):                      # handles on both ends of the work area: drag them
                hr_ = pygame.Rect(min(int(fx(edge_)) - (14 if side_ == "out" else 5), cells.right - 30), ry + 19, 12, 15)
                hot_ = self.hovering(hr_)
                self.rrect(hr_, (255, 205, 60) if hot_ else COLOR_PLAYHEAD, 4)
                self.hit(hr_, lambda mx, my, s_=side_: self.work_drag(s_))
                if hot_:
                    self.hover_hint = "Drag to change where the work area " + ("starts" if side_ == "in" else "ends") + " ([ and ] set it at the playhead)"
        self.pop_clip(pc)

        def scrub(mx, my):
            self.autoscroll = "tlh"                             # the view follows when the playhead is dragged to the edge
            self.goto(frame_at(mx))

            def d(mx, my):
                self.goto(frame_at(mx))
            return d
        self.hit(pygame.Rect(cx0, ry + 4, area_w, 24), scrub)
        pcm = self.push_clip(cells)                           # markers (M adds one, double-click edits it)
        mk_hits = []
        for m in self.markers:
            mxp = fx(m["f"]) + cw / 2
            rpoly(self.screen, tuple(m["color"]), [(mxp - 5, ry + 3), (mxp + 5, ry + 3), (mxp, ry + 12)], 2)
            if m["text"] and cw >= 10:
                self.txt(m["text"], mxp + 8, ry + 2, self.f11, COLOR_MUTED)
            mk_hits.append((pygame.Rect(int(mxp) - 7, ry + 2, 14, 12).clip(cells), m))
        self.pop_clip(pcm)
        for rc, m in mk_hits:
            self.hit(rc, lambda mx, my, m=m: self.marker_click(m))
            self.hit(rc, lambda mx, my, m=m: setattr(self, "ctx", {"pos": (mx, my), "items": [
                ("Edit marker...", lambda: setattr(self, "marker_dlg", m)), ("Delete marker", lambda: self.markers.remove(m))]}), (3,))

        shift = lambda: bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)   # noqa
        used_mattes = {x.matte for x in self.objs if x.matte}
        prev_all = self.push_clip(reg)
        for i, (kind, o, p) in enumerate(rows):
            y = y0 + i * RH - int(self.tl_vy)
            if y + RH < reg.y or y > reg.bottom:
                continue
            if kind == "f":                                  # folded group: one bar, click to unfold
                members = [m for m in self.objs if m.fold_id == p]
                lab = pygame.Rect(tl.x + 8, y, LCW, RH - 2)
                self.rrect(lab, (50, 50, 50), 6)
                draw_icon(self.screen, "tri_r", pygame.Rect(tl.x + 12, y + 2, 20, 20), (200, 200, 200))
                pcl = self.push_clip(lab)
                self.txt("Folded: " + ", ".join(m.name for m in members), tl.x + 40, y + 5, self.f12, COLOR_MUTED)
                self.pop_clip(pcl)
                pcc = self.push_clip(cells)
                for f in range(f0, f1 + 1):
                    pygame.draw.rect(self.screen, (42, 42, 42) if f > self.total else (48, 48, 48), (fx(f), y, max(1, cw - 1), RH - 2))
                self.rrect((fx(1), y + 8, self.total * cw - 1, 8), (72, 72, 72), 4)
                self.pop_clip(pcc)
                if self.hovering(lab):
                    self.hover_hint = "Folded layers - click to unfold"
                self.hit(pygame.Rect(tl.x + 8, y, LCW + area_w, RH - 2).clip(reg), lambda mx, my, fid=p: self.unfold(fid))
                self.row_rects.append((lab, o))
                continue
            sel, hov = o in self.sel or any(i in self.sel for i in o.items), o is self.hover
            lc = self.display_label_color(o)
            lab = pygame.Rect(tl.x + 8, y, LCW, RH - 2)
            if kind == "o":
                o._tl_row_rect = lab
                # [KK] subtelny kolor etykiety w tle wiersza; przy zaznaczeniu lekko przyciemniony + ramka
                row_col = self.layer_tint(lc, selected=sel, hovered=hov)
                self.rrect(lab, row_col, 6)
                self.row_rects.append((lab, o))
                self.hit(lab, lambda mx, my, o=o: self.layer_press(o, my, y0))
                self.hit(lab, lambda mx, my, o=o: self.layer_menu(o, (mx, my)), (3,))
                ch = pygame.Rect(tl.x + 136, y + 2, 20, 20)
                draw_icon(self.screen, "tri_d" if o.expanded else "tri_r", ch, (200, 200, 200))
                if self.hovering(ch):
                    self.hover_hint = "Show the values that can be animated: position, rotation, scale, opacity (U = only animated ones)"
                self.hit(ch, lambda mx, my, o=o: setattr(o, "expanded", not o.expanded))
                ey = pygame.Rect(tl.x + 14, y + 2, 20, 20)
                off_col = (52, 56, 64) if (0.299 * lc[0] + 0.587 * lc[1] + 0.114 * lc[2]) > 145 else (112, 118, 128)
                self.eye_icon(ey.centerx, ey.centery, (238, 240, 244) if o.visible else off_col)
                if self.hovering(ey):
                    self.hover_hint = "Show / hide layer"
                self.hit(ey, lambda mx, my, o=o: self.toggle_flag(o, "visible"))
                lk = pygame.Rect(tl.x + 36, y + 2, 20, 20)
                self.lock_icon(lk.centerx, lk.centery, (238, 240, 244) if o.locked else off_col, o.locked)
                if self.hovering(lk):
                    self.hover_hint = "Lock layer (locked layers cannot be picked on the artboard)"
                self.hit(lk, lambda mx, my, o=o: self.toggle_flag(o, "locked"))
                dot = pygame.Rect(tl.x + 60, y + 2, 20, 20)
                self.rrect((dot.centerx - 7, dot.centery - 6, 14, 12), lc, 3)
                if self.hovering(dot):
                    self.hover_hint = "Layer label colour - click to change"
                self.hit(dot, lambda mx, my, o=o: self.label_menu(o, (mx, my)))
                pcl = self.push_clip((tl.x + 8, y, LCW, RH))
                self.draw_layer_type_icon(o, pygame.Rect(tl.x + 114, y + 3, 16, 16))
                rid = f"rename_{id(o)}"
                if self.edit and self.edit.get("id") == rid:
                    self.field((tl.x + 160, y + 1, LCW - 166, RH - 4), o.name, lambda s, o=o: self.rename_obj(o, s), rid)
                else:
                    nx_ = tl.x + 160 + (12 * min(self.obj_depth(o), 5) if getattr(o, 'parent', None) and 'Knob' not in o.name else 0)
                    kids_ = any(c.parent is o and not self.is_controller(c) for c in self.objs)
                    # [KK] kontrast nazwy i numeru warstwy zależny od jasności tła wiersza
                    luma = 0.299 * row_col[0] + 0.587 * row_col[1] + 0.114 * row_col[2]
                    if sel and luma > 155:
                        name_col = (18, 22, 28)
                        num_col = (45, 52, 64)
                    elif sel:
                        name_col = (248, 250, 252)
                        num_col = (210, 218, 228)
                    else:
                        name_col = (232, 236, 242) if luma < 140 else (24, 28, 34)
                        num_col = COLOR_MUTED
                    self.txt(o.layer_num or "", tl.x + 92, y + RH // 2, self.f11, num_col, center=True)
                    self.txt(self.fit_text(o.name, self.f11, max(24, tl.x + LCW - (46 if kids_ else 26) - nx_)),
                             nx_, y + 5, self.f11, name_col)
                    if o.name in used_mattes:
                        self.txt("a", tl.x + LCW - 16, y + 4, self.fb, COLOR_TEAL)
                        if self.hovering(pygame.Rect(tl.x + LCW - 22, y, 20, RH)):
                            self.hover_hint = "Alpha matte of: " + ", ".join(x.name for x in self.objs if x.matte == o.name)
                    if any(c.parent is o and not self.is_controller(c) for c in self.objs):
                        gr = pygame.Rect(tl.x + LCW - 40, y + 2, 20, 20)
                        draw_icon(self.screen, "tri_r" if o.collapsed else "tri_d", gr, (200, 200, 205))
                        if self.hovering(gr):
                            self.hover_hint = "Show / hide the layers parented to this one"
                        self.hit(gr, lambda mx, my, o=o: setattr(o, "collapsed", not o.collapsed))
                self.pop_clip(pcl)
            else:
                self.rrect(lab, (34, 34, 34), 6)
                lab = pygame.Rect(tl.x + 58, y, LCW - 72, RH - 2)
                if self.sel_prop == (o, p):
                    self.rrect(lab, COLOR_ACCENT, 6)
                self.hit(lab, lambda mx, my, o=o, p=p: setattr(self, "sel_prop", (o, p)))
                self.hit(lab, lambda mx, my, o=o: setattr(self, "ctx", {"pos": (mx, my), "items": [
                    ("Separate X and Y", lambda: self.set_sep_xy(o, True), None, o.sep_xy),
                    ("Position as one value", lambda: self.set_sep_xy(o, False), None, not o.sep_xy),
                ]}) if p in ("x", "y") else None, (3,))
                self.txt("Position" if (p == "x" and not o.sep_xy) else PROP_LABEL[p], tl.x + 60, y + 6, self.f11,
                         COLOR_MUTED if self.sel_prop != (o, p) else (255, 255, 255))
                swr = pygame.Rect(tl.x + 36, y + 2, 20, RH - 4)
                on = self.watched(o, p)
                scol = COLOR_ACCENT_L if on else (95, 95, 102)
                pygame.draw.circle(self.screen, scol, swr.center, 6, 2)
                pygame.draw.line(self.screen, scol, swr.center, (swr.centerx, swr.centery - 4), 1)
                pygame.draw.line(self.screen, scol, swr.center, (swr.centerx + 3, swr.centery), 1)
                if self.hovering(swr):
                    self.hover_hint = "Stopwatch: click to be able to animate this value (K then keys it). Clicking again removes its keyframes"
                self.hit(swr, lambda mx, my, o=o, p=p: self.set_watch(o, p))
                pwr = pygame.Rect(tl.x + 8 + LCW - 52, y + 4, 16, RH - 8)
                self._pw_rects[(id(o), p)] = pwr
                pw_hot = self.hovering(pwr)
                pygame.draw.circle(self.screen, (120, 210, 255) if pw_hot else (130, 145, 170), pwr.center, 5, 2 if pw_hot else 1)
                if pw_hot:
                    self.hover_hint = "Pick-whip: drag onto a layer or controller to drive this property"
                self.hit(pwr, lambda mx, my, o=o, p=p, ctr=pwr.center: (self._pw_start(o, p, ctr), self._pw_motion)[1])
                fxr = pygame.Rect(tl.x + 8 + LCW - 32, y + 4, 22, RH - 8)
                self.txt("fx", fxr.centerx, fxr.centery, self.fb, COLOR_YELLOW if p in o.expr else (90, 90, 96), center=True)
                if self.hovering(fxr):
                    self.hover_hint = "Expression: click to add / remove (e.g. layer('Null Control 1').x + 100)"
                self.hit(fxr, lambda mx, my, o=o, p=p: self.toggle_expr(o, p))

            pc = self.push_clip(cells)
            if cw >= 9:                                      # zoomed in far enough: the frame grid appears
                for f in range(f0, f1 + 1):
                    col = (42, 42, 42) if f > self.total else ((54, 54, 54) if f % 5 == 0 else (48, 48, 48))
                    pygame.draw.rect(self.screen, col, (fx(f), y, max(1, cw - 1), RH - 2))
            else:                                            # zoomed out: flat grey, the scene end is marked by a darker area
                pygame.draw.rect(self.screen, (48, 48, 48), (cx0, y, max(0, fx(self.total + 1) - cx0), RH - 2))
                pygame.draw.rect(self.screen, (42, 42, 42), (max(cx0, fx(self.total + 1)), y, area_w, RH - 2))
            pygame.draw.line(self.screen, (30, 30, 30), (cx0, y + RH - 1), (cx0 + area_w, y + RH - 1))      # line between layers
            kf = sorted(set(o.key_frames("x")) | set(o.key_frames("y"))) if (p == "x" and not o.sep_xy) else o.key_frames(p)
            if kind == "o":
                lo, hi = o.t_in, o.t_out or self.total      # the bar is the layer's in / out - not its keyframes
                bar = pygame.Rect(fx(lo), y + 4, (hi - lo + 1) * cw - 1, 16)
                self.rrect(bar, lc if sel else shade(lc, 0.8), 6)
                if o.kind == "vlayer":                               # empty frames are holes in the bar
                    mk_ = sorted(o.phases)
                    for i_, f_ in enumerate(mk_):
                        if o.pmap.get(f_, 0) == -1:
                            a_, b_ = max(f_, lo), min((mk_[i_ + 1] - 1) if i_ + 1 < len(mk_) else hi, hi)
                            if b_ >= a_:
                                hole = pygame.Rect(int(fx(a_)), y + 3, max(2, int((b_ - a_ + 1) * cw) - 1), 18)
                                pygame.draw.rect(self.screen, (48, 48, 48), hole)
                                pygame.draw.rect(self.screen, (30, 30, 34), hole, 1)
                if o.collapsed:                                      # folded: a thin line under the bar shows the span of everything inside it
                    ds = self.descendants(o)
                    if ds:
                        lo2, hi2 = min(d.t_in for d in ds), max((d.t_out or self.total) for d in ds)
                        pygame.draw.rect(self.screen, mix(lc, (255, 255, 255), 0.55), (fx(lo2), y + RH - 7, (hi2 - lo2 + 1) * cw - 1, 3))
                        pygame.draw.line(self.screen, (255, 255, 255), (fx(hi2) + cw - 1, y + RH - 10), (fx(hi2) + cw - 1, y + RH - 3), 2)
                for ph_f in (o.phases if cw >= 8 else []):  # a new drawing starts here: a black line and a black dot (hidden when zoomed far out)
                    px = fx(ph_f)
                    pygame.draw.line(self.screen, (18, 18, 18), (px, y + 3), (px, y + RH - 5), 2)
                    pygame.draw.circle(self.screen, (0, 0, 0), (int(px + cw / 2 + 1), y + 12), 3)
                for a, b in zip(kf, kf[1:]):
                    xa, xb = fx(a) + cw / 2, fx(b) + cw / 2
                    pygame.draw.line(self.screen, (235, 235, 240), (xa, y + 12), (xb, y + 12))
                    L = xb - xa
                    e = o.ease.get(a, DEFAULT_EASE)
                    if L >= 32 and not (len(e) > 2 and e[2]):
                        ox_, ix_ = xa + clamp(e[0] * L, 10, L / 2 - 2), xb - clamp(e[1] * L, 10, L / 2 - 2)
                        rpoly(self.screen, (255, 255, 255), [(ox_ - 3, y + 8), (ox_ + 4, y + 12), (ox_ - 3, y + 16)], 1)
                        rpoly(self.screen, (255, 255, 255), [(ix_ + 3, y + 8), (ix_ - 4, y + 12), (ix_ + 3, y + 16)], 1)
            rowk = []
            for k in kf:
                item = (o, None if kind == "o" else p, k)
                selk = item in self.kf_sel
                ctr = (fx(k) + cw / 2, y + 12)
                hk = self.hovering(pygame.Rect(int(ctr[0]) - 7, y + 5, 14, 14))
                sz = 7 if (hk or selk) else 5                                  # keys grow a little on hover
                rdiamond(self.screen, ctr, sz + 2, (18, 18, 18), True)         # dark outline separates them from the lines
                rdiamond(self.screen, ctr, sz, COLOR_YELLOW if selk else ((255, 255, 255) if kind == "o" else (200, 200, 210)), True)
                rowk.append((pygame.Rect(int(ctr[0]) - 7, y + 5, 14, 14).clip(cells), item))
                self.kf_rects.append(rowk[-1])
            if kind == "o" and id(o) in fsel:                  # selected frames next to each other are ONE light block with yellow edges
                for a_, b_ in self.runs_of(fsel[id(o)]):
                    if b_ < f0 or a_ > f1:
                        continue
                    fr_rc = pygame.Rect(int(fx(a_)), y + 1, max(3, int((b_ - a_ + 1) * cw) - 1), RH - 4)
                    self.draw_alpha([fr_rc.topleft, fr_rc.topright, fr_rc.bottomright, fr_rc.bottomleft], 38, lambda sf, p: pygame.draw.polygon(sf, (255, 255, 255), p))
                    pygame.draw.rect(self.screen, (255, 255, 255), fr_rc, 2, border_radius=3)
                    for ex_ in (pygame.Rect(fr_rc.x - 1, fr_rc.y, 4, fr_rc.h), pygame.Rect(fr_rc.right - 3, fr_rc.y, 4, fr_rc.h)):
                        pygame.draw.rect(self.screen, (255, 205, 60) if self.hovering(ex_.inflate(6, 0)) else (230, 160, 40), ex_, border_radius=2)
            self.pop_clip(pc)
            row = pygame.Rect(cx0, y, area_w, RH - 2).clip(reg)
            self.row_rects.append((row, o))
            if kind == "p":
                self.prop_rects.append((pygame.Rect(tl.x + 8, y, LCW + area_w + 8, RH - 2).clip(reg), o, p))

            def left(mx, my, o=o):
                x0, y0, base = mx, my, list(self.kf_sel) if shift() else []
                moved = [False]
                if not shift():
                    self.kf_sel = []

                def d(mx, my):                                  # drag on the empty grid: a rectangle selects keyframes
                    if not moved[0] and math.hypot(mx - x0, my - y0) < 5:
                        return
                    moved[0] = True
                    self.autoscroll = "tl"         # continue the marquee selection at the top or bottom edge
                    self.tl_marquee = pygame.Rect(min(x0, mx), min(y0, my), abs(mx - x0), abs(my - y0))
                    hit_ = [it for rc, it in self.kf_rects if rc.colliderect(self.tl_marquee)]
                    self.kf_sel = base + [it for it in hit_ if it not in base]

                def end():
                    self.tl_marquee = None
                    if not moved[0]:                           # a plain click: move the playhead and drop the layer selection
                        self.goto(frame_at(x0))
                        if not shift():
                            self.sel = []
                self.drag_end = end
                return d
            self.hit(row, left)
            self.hit(row, lambda mx, my, o=o, p=p, kind=kind: self.cell_menu(o, None if kind == "o" else p, frame_at(mx), (mx, my)), (3,))
            if kind == "p" and p in o.expr:                # expression editor sits right on the property row
                self.field((cx0 + 8, y + 1, max(80, min(area_w - 16, 440)), RH - 4), o.expr[p],
                           lambda s, o=o, p=p: self.set_expr(o, p, s), f"tlexpr_{o.name}_{p}",
                           hint="Expression - Enter to apply")
            if kind == "o":
                lo_, hi_ = o.t_in, o.t_out or self.total               # drag the bar ends to trim, the bar itself to move the layer
                bar_r = pygame.Rect(int(fx(lo_)) + 7, y + 4, max(1, int((hi_ - lo_ + 1) * cw) - 14), 16).clip(cells)
                self.hit(bar_r, lambda mx, my, o=o: self.layer_time_drag(o, mx, frame_at))
                re_l = pygame.Rect(int(fx(lo_)) - 12, y + 3, 16, 18).clip(cells)
                re_r = pygame.Rect(int(fx(hi_) + cw) - 4, y + 3, 16, 18).clip(cells)
                self.tl_edges += [re_l, re_r]
                hl, hr = self.hovering(re_l), self.hovering(re_r)
                if hl or hr:
                    self.hover_hint = "Drag to trim the layer"
                elif self.hovering(bar_r):
                    self.hover_hint = "Drag to move the layer in time"
                if sel or hl or hr or self.hovering(pygame.Rect(cx0, y, area_w, RH)):      # rounded handles on the ends
                    pc2 = self.push_clip(cells)
                    for ex, hv in ((fx(lo_) + 1, hl), (fx(hi_) + cw - 7, hr)):
                        self.rrect((ex - (2 if hv else 0), y + (3 if hv else 6), 6 + (4 if hv else 0), 18 if hv else 12),
                                   (255, 255, 255) if hv else mix(lc, (255, 255, 255), 0.55), 5)
                    self.pop_clip(pc2)
                kf2 = o.key_frames()
                for a, b in zip(kf2, kf2[1:]):
                    xa, xb = fx(a) + cw / 2, fx(b) + cw / 2
                    L = xb - xa
                    e = o.ease.get(a, DEFAULT_EASE)
                    if L >= 32:
                        self.hit(pygame.Rect(int(xa) + 12, y + 6, max(1, int(L) - 24), 12).clip(cells),
                                 lambda mx, my, o=o, a=a: self.open_ease_menu(o, a, (mx, my)), (3,))
                        if not (len(e) > 2 and e[2]):
                            ox_, ix_ = xa + clamp(e[0] * L, 10, L / 2 - 2), xb - clamp(e[1] * L, 10, L / 2 - 2)
                            self.hit(pygame.Rect(int(ox_) - 6, y + 4, 12, 16).clip(cells), self.ease_drag(o, a, 0, xa, xb))
                            self.hit(pygame.Rect(int(ix_) - 6, y + 4, 12, 16).clip(cells), self.ease_drag(o, a, 1, xa, xb))
            if kind == "o" and o.kind == "vlayer":          # the grid of a drawing layer selects frames; keyframes and trim handles still sit on top of it
                self.hit(pygame.Rect(cx0, y, area_w, RH - 2).clip(reg), lambda mx, my, ri=i: self.fr_press(ri, mx, my, y0, self.tl_frame_at))
            for rc, item in rowk:                           # keyframes sit on top of the bar ...
                self.hit(rc, lambda mx, my, item=item: self.kf_press(item, mx))
                self.hit(rc, lambda mx, my, item=item: self.kf_menu(item, (mx, my)), (3,))
            if kind == "o":                                  # ... but the trim handles on its ends are on top of everything
                self.hit(re_l, self.trim_drag(o, True, frame_at))
                self.hit(re_r, self.trim_drag(o, False, frame_at))
            if kind == "o" and id(o) in fsel:                # the yellow edges of the selected frames: drag to make the drawing longer / shorter
                for a_, b_ in self.runs_of(fsel[id(o)]):
                    self.hit(pygame.Rect(int(fx(a_)) - 4, y, 9, RH - 2).clip(reg), lambda mx, my, o=o, a_=a_, b_=b_: self.fr_extend(o, a_, b_, "left", self.tl_frame_at))
                    self.hit(pygame.Rect(int(fx(b_ + 1)) - 5, y, 9, RH - 2).clip(reg), lambda mx, my, o=o, a_=a_, b_=b_: self.fr_extend(o, a_, b_, "right", self.tl_frame_at))
        self.pop_clip(prev_all)
        self._pw_ensure()
        if self._pw:
            src = self._pw["hover_src"]
            hover_rect = self._pw.get("hover_rect")
            if hover_rect is not None:
                pygame.draw.rect(self.screen, (120, 210, 255), hover_rect, 2, border_radius=6)
            elif src is not None and getattr(src, "_tl_row_rect", None):
                pygame.draw.rect(self.screen, (120, 210, 255), src._tl_row_rect, 2, border_radius=6)
            pygame.draw.line(self.screen, (120, 210, 255), self._pw["start"], self._pw["cur"], 2)
            pygame.draw.circle(self.screen, (120, 210, 255), (int(self._pw["cur"][0]), int(self._pw["cur"][1])), 4)

        if self.tl_marquee:                                    # keyframe selection rectangle
            pygame.draw.rect(self.screen, COLOR_ACCENT_L, self.tl_marquee, 1)
        if self.parent_drop:                                  # drop target: the whole parent row is highlighted
            pr = pygame.Rect(tl.x + 6, self.parent_drop[1], tl.w - 12, RH)
            pygame.draw.rect(self.screen, COLOR_ACCENT_L, pr, 2, border_radius=6)
        if self.reorder:                                      # where the dragged layer will land
            pygame.draw.line(self.screen, COLOR_PLAYHEAD, (tl.x + 8, self.reorder[2]), (cx0 + area_w, self.reorder[2]), 3)
        vt = pygame.Rect(tl.right - 16, y0, 8, reg.h)       # vertical scrollbar
        self.rrect(vt, (46, 46, 46), 4)
        if self.tl_vmax > 0:
            th = max(24, int(vt.h * reg.h / (len(rows) * RH)))
            ty = vt.y + int((vt.h - th) * self.tl_vy / self.tl_vmax)
            self.rrect((vt.x, ty, 8, th), COLOR_THUMB, 4)

            def vstart(mx, my):
                grab = my - ty

                def u(mx, my):
                    self.tl_vy = clamp((my - grab - vt.y) / max(1, vt.h - th), 0, 1) * self.tl_vmax
                return u
            self.hit(vt.inflate(8, 0), vstart)
        px = fx(self.frame) + cw / 2                        # blue playhead
        if cx0 <= px <= cx0 + area_w:
            pygame.draw.line(self.screen, COLOR_PLAYHEAD, (px, ry + 24), (px, tl.bottom - 6), 2)
            rpoly(self.screen, COLOR_PLAYHEAD, [(px - 6, ry + 8), (px + 6, ry + 8), (px, ry + 24)], 2)

    def draw_bar(self):
        """Bottom bar: hints on the left, timeline zoom slider and horizontal scrollbar."""
        b = self.r_bar
        pygame.draw.rect(self.screen, COLOR_TL, b)
        zx = int(self.W * 0.42) // 8 * 8
        hint = self.hover_hint or TOOL_INFO.get(self.tool, ("", "", ""))[2]
        self.txt("Hints", 16, b.y + 5, self.fb, COLOR_MUTED)
        pc = self.push_clip((64, b.y, max(0, zx - 80), b.h))
        self.txt(hint, 64, b.y + 5, self.f11, COLOR_TEXT)
        self.pop_clip(pc)
        draw_icon(self.screen, "mtn_s", pygame.Rect(zx, b.y + 4, 16, 16), (150, 150, 150))
        draw_icon(self.screen, "mtn_l", pygame.Rect(zx + 104, b.y + 4, 20, 16), (150, 150, 150))
        track = pygame.Rect(zx + 24, b.centery - 2, 72, 4)
        self.rrect(track, (70, 70, 70), 2)
        t = (self.tl_zoom - 1) / 7
        pygame.draw.circle(self.screen, (220, 220, 220), (track.x + int(track.w * t), track.centery), 5)

        def zstart(mx, my):
            def upd(mx, my):
                self.tl_zoom = 1 + 7 * clamp((mx - track.x) / track.w, 0, 1)
            upd(mx, my)
            return upd
        self.hit(track.inflate(16, 16), zstart)
        if self.hovering(track.inflate(16, 16)):
            self.hover_hint = "Timeline zoom (Alt + scroll)"
        sx = zx + 144
        sw = max(40, self.W - 16 - sx)
        tr = pygame.Rect(sx, b.centery - 4, sw, 8)
        self.rrect(tr, (46, 46, 46), 4)
        total_w = max(1.0, self.tl_cw * (self.total + EXTRA))
        tw = int(clamp(sw * self.tl_area / total_w, 24, sw))
        tx = sx + ((sw - tw) * self.tl_off / self.tl_max if self.tl_max > 0 else 0)
        self.rrect((tx, tr.y, tw, 8), COLOR_THUMB, 4)          # #4F4F4F

        def sstart(mx, my):
            grab = mx - tx

            def upd(mx, my):
                if self.tl_max > 0 and sw > tw:
                    self.tl_off = clamp((mx - grab - sx) / (sw - tw), 0, 1) * self.tl_max
            return upd
        self.hit(tr.inflate(0, 10), sstart)

    def tl_wheel(self, dy, dx, pos, mods):
        if mods & pygame.KMOD_ALT:                              # Alt + scroll = zoom around the cursor
            old = max(1.0, self.tl_cw)
            cx_ = getattr(self, "tl_cx0", 0)
            ph_x = (self.frame - 0.5) * old - self.tl_off                         # where the playhead is on screen: it stays there
            self.tl_zoom = clamp(self.tl_zoom * (1.15 ** (dy or dx)), 6.0 / max(4.0, self.tl_area / (self.total + EXTRA)), 14.0)      # zooming out stops where it is still readable
            new = max(4.0, self.tl_area / (self.total + EXTRA)) * self.tl_zoom
            self.tl_off = max(0.0, (self.frame - 0.5) * new - ph_x)
        elif dx or (mods & pygame.KMOD_SHIFT):                  # Shift + scroll / sideways scroll = along time
            self.tl_off = clamp(self.tl_off - (dx or dy) * 30, 0, self.tl_max)
        else:                                                   # plain scroll = up / down through the layers
            self.tl_vy = clamp(self.tl_vy - dy * RH, 0, self.tl_vmax)


import re as _pw_re

def _pw_expr_ref_names(obj, known_by_name):
    expr = getattr(obj, "expr", None)
    if not isinstance(expr, dict):
        return ()
    text = " ".join(str(v) for v in expr.values() if v)
    found = {}
    for name in _pw_re.findall(r"""(?:layer|world)\(\s*['"]([^'"]+)['"]\s*\)""", text):
        dep = known_by_name.get(name)
        if dep is not None:
            found[id(dep)] = dep
    return tuple(found.values())

def _pw_creates_link_cycle(target, src, all_objects=None, max_depth=64):
    if target is None or src is None:
        return False
    if target is src:
        return True
    objs = all_objects or []
    known_by_name = {
        getattr(o, "name"): o
        for o in objs
        if getattr(o, "name", None)
    }
    target_id = id(target)
    visited = set()

    def dfs(node, depth):
        if depth > max_depth:
            return True
        nid = id(node)
        if nid == target_id:
            return True
        if nid in visited:
            return False
        visited.add(nid)
        parent = getattr(node, "parent", None)
        if parent is not None and dfs(parent, depth + 1):
            return True
        for dep in _pw_expr_ref_names(node, known_by_name):
            if dfs(dep, depth + 1):
                return True
        return False
    return dfs(src, 0)

