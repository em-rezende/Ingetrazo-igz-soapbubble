# -*- coding: utf-8 -*-
# =========================================================================
# Plugin: igz_soapbubble
# Arquivo: core/igz_soapbubble.py
# Descrição: Creates soap bubble / skin surfaces from 3D contours or
#            parametric presets and applies positive/negative bubble pressure
#            directly in the IngeTrazo Viewport via SnapshotImport.
# =========================================================================
"""Core logic for Soap Bubble."""

import json
import math
from pathlib import Path
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QAction,
    QIcon,
    QPalette,
    QVector3D,
)
from PySide6.QtWidgets import (
    QApplication,
    QMessageBox,
    QToolBar,
)

from core.history import SnapshotImport

try:
    from _igz_soapbubble_core.dialogs import (
        DEFAULT_DIALOG_STRINGS,
        MODE_FROM_SELECTION,
        MODE_HYPER_PARABOLOID,
        MODE_PNEUMATIC,
        MODE_SADDLE,
        BubblePressureDialog,
        ResultDialog,
        SoapBubbleDialog,
    )
except ImportError:
    from dialogs import (
        DEFAULT_DIALOG_STRINGS,
        MODE_FROM_SELECTION,
        MODE_HYPER_PARABOLOID,
        MODE_PNEUMATIC,
        MODE_SADDLE,
        BubblePressureDialog,
        ResultDialog,
        SoapBubbleDialog,
    )

PLUGIN_NAME = "Soap Bubble"
TOOLBAR_OBJECT_NAME = "igz_soapbubble_toolbar"
_PRESSURE_UNDO_STACK = []
_PRESSURE_REDO_STACK = []

STRINGS = {
    **DEFAULT_DIALOG_STRINGS,
    "TOOLBAR_TITLE": "Soap Bubble",
    "ACTION_CREATE_SURFACE": "Create Soap Bubble Surface…",
    "TOOLTIP_CREATE_SURFACE": (
        "Create a soap bubble or skin surface directly in the IngeTrazo Viewport."
    ),
    "ACTION_APPLY_PRESSURE": "Apply Bubble Pressure…",
    "TOOLTIP_APPLY_PRESSURE": (
        "Inflate or depress an existing skin/mesh with positive or negative pressure."
    ),
    "ERR_NO_VIEWPORT": "No active Viewport with history is available in IngeTrazo.",
    "ERR_NO_CONTOUR": (
        "Select at least 3 edges or points forming a 3D contour in the Viewport "
        "before using this mode."
    ),
    "ERR_NO_MESH": "No target mesh found in the active scene.",
    "ERR_NO_FACES": "No mesh faces found in the active scene to apply bubble pressure.",
    "ERR_CREATE_FAILED": "Failed to create surface in the Viewport:\n{error}",
    "ERR_PRESSURE_FAILED": "Failed to apply bubble pressure in the Viewport:\n{error}",
}

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
_I18N_DIR = _PLUGIN_ROOT / "i18n"
_ICONS_DIR = _PLUGIN_ROOT / "icons"
_SOURCE_LANG = "en"
_LOCALE_CACHE = {}
_ACTIVE_LANG = None
_ACTIVE_STRINGS = None

_LANG_FILE_ALIASES = {
    "pt-br": "pt-BR.json",
    "pt_br": "pt-BR.json",
    "pt": "pt-BR.json",
    "de": "de.json",
    "fr": "fr.json",
    "it": "it.json",
    "es": "es.json",
    "zh": "zh.json",
    "zh-cn": "zh.json",
    "zh_cn": "zh.json",
    "zh-hans": "zh.json",
    "zh-tw": "zh.json",
    "zh_tw": "zh.json",
    "zh-hant": "zh.json",
}


def _get_current_program_lang():
    """Returns active IngeTrazo language code via core.i18n.current_language()."""
    try:
        from core.i18n import current_language
        lang = current_language()
        if lang:
            return str(lang).strip()
    except Exception:
        pass
    return _SOURCE_LANG


def _load_locale_dict(lang_code):
    """Loads locale JSON dictionary (cached per normalized language code)."""
    norm = str(lang_code or _SOURCE_LANG).strip().replace("_", "-").lower()
    norm = norm.split(".", 1)[0]

    if norm in _LOCALE_CACHE:
        return _LOCALE_CACHE[norm]

    if norm in ("en", "en-us", "en-gb"):
        _LOCALE_CACHE[norm] = {}
        return {}

    filename = _LANG_FILE_ALIASES.get(norm)
    if not filename:
        base_lang = norm.split("-", 1)[0]
        filename = _LANG_FILE_ALIASES.get(base_lang)

    loaded = {}
    if filename:
        candidates = [
            _I18N_DIR / filename,
            _PLUGIN_ROOT / "locales" / filename,
            _PLUGIN_ROOT / "lang" / filename,
            _PLUGIN_ROOT / filename,
        ]
        for path in candidates:
            if path.is_file():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        loaded = {
                            str(k): str(v)
                            for k, v in data.items()
                            if not str(k).startswith("_") and isinstance(v, str) and v.strip()
                        }
                    break
                except Exception:
                    pass

    _LOCALE_CACHE[norm] = loaded
    return loaded


def _active_strings():
    """Returns STRINGS merged with the currently active program language JSON."""
    global _ACTIVE_LANG, _ACTIVE_STRINGS
    lang = _get_current_program_lang()
    if lang != _ACTIVE_LANG or _ACTIVE_STRINGS is None:
        _ACTIVE_LANG = lang
        merged = dict(STRINGS)
        merged.update(_load_locale_dict(lang))
        _ACTIVE_STRINGS = merged
    return _ACTIVE_STRINGS


def _t(key, **kwargs):
    strings = _active_strings()
    template = strings.get(key, STRINGS.get(key, key))
    return template.format(**kwargs) if kwargs else template


def _load_icon(base_name, window):
    """Loads SVG icon from plugin `icons/` directory respecting theme palette."""
    if not base_name or not _ICONS_DIR.is_dir():
        return QIcon()
    if base_name.endswith(".svg"):
        base_name = base_name[:-4]

    is_dark = True
    try:
        if window is not None:
            bg = window.palette().color(QPalette.Window)
            is_dark = bg.lightness() < 128
    except Exception:
        pass

    candidates = (
        [base_name + "_light.svg", base_name + ".svg"]
        if is_dark
        else [base_name + ".svg", base_name + "_light.svg"]
    )
    for name in candidates:
        path = _ICONS_DIR / name
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return QIcon()


def _resolve_viewport_and_window(app):
    """Resolves active IngeTrazo Viewport and main window."""
    window = getattr(app, "window", None)
    viewport = getattr(app, "viewport", None)

    if viewport is None:
        qapp = QApplication.instance()
        if qapp is not None:
            mw = next(
                (w for w in qapp.topLevelWidgets() if type(w).__name__ == "MainWindow"),
                None,
            )
            if mw is not None:
                if window is None:
                    window = mw
                viewport = getattr(mw, "viewport", None)

    if window is None and viewport is not None and hasattr(viewport, "window"):
        window = viewport.window()

    return viewport, window


def _to_xyz(obj):
    """Converts a point/vertex/QVector3D/object with x,y,z into (x, y, z) tuple."""
    if obj is None:
        return None
    if isinstance(obj, QVector3D):
        return (float(obj.x()), float(obj.y()), float(obj.z()))
    if hasattr(obj, "position"):
        return _to_xyz(getattr(obj, "position"))
    if hasattr(obj, "pos") and callable(getattr(obj, "pos")):
        return _to_xyz(obj.pos())
    if hasattr(obj, "pos") and not callable(getattr(obj, "pos")):
        return _to_xyz(obj.pos)
    if hasattr(obj, "x") and hasattr(obj, "y") and hasattr(obj, "z"):
        x = obj.x() if callable(obj.x) else obj.x
        y = obj.y() if callable(obj.y) else obj.y
        z = obj.z() if callable(obj.z) else obj.z
        return (float(x), float(y), float(z))
    if isinstance(obj, (tuple, list)) and len(obj) >= 3:
        return (float(obj[0]), float(obj[1]), float(obj[2]))
    return None


def _dist3(a, b):
    return math.sqrt(
        (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
    )


def _extract_edge_endpoints(edge):
    """Extracts (p_start, p_end) from an edge object."""
    for attr in ("vertices", "verts", "points", "pts", "endpoints"):
        if hasattr(edge, attr):
            val = getattr(edge, attr)
            seq = val() if callable(val) else val
            if seq is not None:
                items = list(seq)
                if len(items) >= 2:
                    p0 = _to_xyz(items[0])
                    p1 = _to_xyz(items[-1])
                    if p0 is not None and p1 is not None:
                        return p0, p1

    for a_name, b_name in (("start", "end"), ("v0", "v1"), ("a", "b"), ("p0", "p1")):
        if hasattr(edge, a_name) and hasattr(edge, b_name):
            p0 = _to_xyz(getattr(edge, a_name))
            p1 = _to_xyz(getattr(edge, b_name))
            if p0 is not None and p1 is not None:
                return p0, p1

    return None


def _order_segments_into_loop(segments, tol=1e-4):
    """Orders line segments into a continuous 3D contour loop."""
    if not segments:
        return []

    remaining = list(segments)
    first_a, first_b = remaining.pop(0)
    ordered_pts = [first_a, first_b]

    progressed = True
    while remaining and progressed:
        progressed = False
        tail = ordered_pts[-1]
        head = ordered_pts[0]

        for idx, (a, b) in enumerate(remaining):
            if _dist3(tail, a) <= tol:
                ordered_pts.append(b)
                remaining.pop(idx)
                progressed = True
                break
            if _dist3(tail, b) <= tol:
                ordered_pts.append(a)
                remaining.pop(idx)
                progressed = True
                break
            if _dist3(head, b) <= tol:
                ordered_pts.insert(0, a)
                remaining.pop(idx)
                progressed = True
                break
            if _dist3(head, a) <= tol:
                ordered_pts.insert(0, b)
                remaining.pop(idx)
                progressed = True
                break

    if len(ordered_pts) > 2 and _dist3(ordered_pts[0], ordered_pts[-1]) <= tol:
        ordered_pts.pop()

    return ordered_pts


def _extract_contour_from_scene(scene):
    """Extracts ordered 3D points (x, y, z) from current scene selection."""
    sel = getattr(scene, "selection", None)
    if not sel:
        return None

    items = list(sel) if not isinstance(sel, (set, dict)) else list(sel)
    if not items:
        return None

    if len(items) == 1:
        single = items[0]
        for attr in ("vertices", "verts", "points", "pts", "loop", "boundary"):
            if hasattr(single, attr):
                val = getattr(single, attr)
                seq = val() if callable(val) else val
                if seq is not None:
                    pts = [_to_xyz(p) for p in seq]
                    pts = [p for p in pts if p is not None]
                    if len(pts) >= 3:
                        return pts

    segments = []
    for it in items:
        ep = _extract_edge_endpoints(it)
        if ep is not None:
            segments.append(ep)

    if segments:
        loop = _order_segments_into_loop(segments)
        if len(loop) >= 3:
            return loop

    direct_pts = [_to_xyz(it) for it in items]
    direct_pts = [p for p in direct_pts if p is not None]
    if len(direct_pts) >= 3:
        return direct_pts

    return None


def _resample_closed_loop(loop_pts, total_samples):
    """Resamples a closed 3D loop into `total_samples` equidistant points."""
    n_pts = len(loop_pts)
    if n_pts < 3 or total_samples < 4:
        return loop_pts

    closed = list(loop_pts) + [loop_pts[0]]
    seg_lengths = [_dist3(closed[k], closed[k + 1]) for k in range(n_pts)]
    total_len = sum(seg_lengths)
    if total_len <= 1e-9:
        return [loop_pts[0]] * total_samples

    cum_len = [0.0]
    for s in seg_lengths:
        cum_len.append(cum_len[-1] + s)

    sampled = []
    seg_idx = 0
    for k in range(total_samples):
        target_d = total_len * (k / total_samples)
        while seg_idx < n_pts - 1 and cum_len[seg_idx + 1] < target_d:
            seg_idx += 1
        d0 = cum_len[seg_idx]
        d1 = cum_len[seg_idx + 1]
        span = max(1e-12, d1 - d0)
        t = max(0.0, min(1.0, (target_d - d0) / span))
        p0 = closed[seg_idx]
        p1 = closed[seg_idx + 1]
        sampled.append((
            p0[0] + (p1[0] - p0[0]) * t,
            p0[1] + (p1[1] - p0[1]) * t,
            p0[2] + (p1[2] - p0[2]) * t,
        ))

    return sampled


def _build_border_grid_from_loop(loop_pts, n):
    """Maps a closed 3D contour of size 4*n onto an (n+1)x(n+1) grid border."""
    border_count = 4 * n
    ring = _resample_closed_loop(loop_pts, border_count)
    if len(ring) < border_count:
        ring = [loop_pts[k % len(loop_pts)] for k in range(border_count)]

    grid = [[[0.0, 0.0, 0.0] for _ in range(n + 1)] for _ in range(n + 1)]
    fixed = [[False for _ in range(n + 1)] for _ in range(n + 1)]

    idx = 0
    for j in range(n):
        grid[0][j] = list(ring[idx])
        fixed[0][j] = True
        idx += 1
    for i in range(n):
        grid[i][n] = list(ring[idx])
        fixed[i][n] = True
        idx += 1
    for j in range(n, 0, -1):
        grid[n][j] = list(ring[idx])
        fixed[n][j] = True
        idx += 1
    for i in range(n, 0, -1):
        grid[i][0] = list(ring[idx])
        fixed[i][0] = True
        idx += 1

    for i in range(1, n):
        v_t = i / n
        for j in range(1, n):
            u_t = j / n
            top = grid[0][j]
            bot = grid[n][j]
            left = grid[i][0]
            right = grid[i][n]

            c00 = grid[0][0]
            c01 = grid[0][n]
            c10 = grid[n][0]
            c11 = grid[n][n]

            interp_v = [(1.0 - v_t) * top[k] + v_t * bot[k] for k in range(3)]
            interp_u = [(1.0 - u_t) * left[k] + u_t * right[k] for k in range(3)]
            bilinear = [
                (1.0 - v_t) * ((1.0 - u_t) * c00[k] + u_t * c01[k])
                + v_t * ((1.0 - u_t) * c10[k] + u_t * c11[k])
                for k in range(3)
            ]
            grid[i][j] = [
                interp_v[k] + interp_u[k] - bilinear[k] for k in range(3)
            ]

    return grid, fixed


def _compute_face_normal(pts):
    """Computes unit normal for a polygon/quad/triangle from ordered 3D points."""
    p0, p1, p2 = pts[0], pts[1], pts[2]
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length <= 1e-12:
        return (0.0, 0.0, 1.0)
    return (nx / length, ny / length, nz / length)


def _orient_faces_upward_if_needed(vertices, faces, force_flip=False):
    """Orients faces from 3D contour so front face points up (opposite to purple)."""
    if not faces:
        return faces

    sum_nz = 0.0
    for quad in faces:
        pts = [vertices[idx] for idx in quad]
        _, _, nz = _compute_face_normal(pts)
        sum_nz += nz

    avg_nz = sum_nz / len(faces)
    should_reverse = (avg_nz > 0.0) ^ bool(force_flip)
    if not should_reverse:
        return faces

    return [tuple(reversed(quad)) for quad in faces]


def _generate_surface_grid(
    mode=MODE_FROM_SELECTION,
    radius=5.0,
    height=1.5,
    subdivisions=20,
    relax_steps=45,
    contour_loop=None,
    flip_normals=False,
):
    """Generates regular (u, v) grid with fixed border and membrane relaxation."""
    n = max(4, int(subdivisions))

    if mode == MODE_FROM_SELECTION and contour_loop and len(contour_loop) >= 3:
        grid, fixed = _build_border_grid_from_loop(contour_loop, n)
        if abs(height) > 1e-9:
            for i in range(1, n):
                v = -1.0 + 2.0 * (i / n)
                for j in range(1, n):
                    u = -1.0 + 2.0 * (j / n)
                    dome = max(0.0, 1.0 - (u * u + v * v))
                    grid[i][j][2] += height * dome
    else:
        grid = [[[0.0, 0.0, 0.0] for _ in range(n + 1)] for _ in range(n + 1)]
        fixed = [[False for _ in range(n + 1)] for _ in range(n + 1)]

        for i in range(n + 1):
            v = -1.0 + 2.0 * (i / n)
            for j in range(n + 1):
                u = -1.0 + 2.0 * (j / n)
                is_border = (i == 0 or i == n or j == 0 or j == n)

                if mode == MODE_PNEUMATIC:
                    r_max = max(abs(u), abs(v))
                    r_norm = math.hypot(u, v)
                    if r_max > 1e-9 and r_norm > 1e-9:
                        scale = (r_max / r_norm) * min(1.0, r_norm)
                        x = radius * u * scale
                        y = radius * v * scale
                    else:
                        x, y = 0.0, 0.0

                    radial_sq = min(1.0, (x * x + y * y) / max(1e-9, radius * radius))
                    z = height * (1.0 - radial_sq) if not is_border else 0.0

                elif mode == MODE_HYPER_PARABOLOID:
                    x = radius * u
                    y = radius * v
                    z = height * u * v

                else:
                    x = radius * u
                    y = radius * v
                    z = height * (u * u - v * v) * 0.5
                    if is_border:
                        angle = math.atan2(v, u)
                        z = height * 0.5 * math.cos(2.0 * angle)

                grid[i][j] = [x, y, z]
                if is_border or mode == MODE_HYPER_PARABOLOID:
                    fixed[i][j] = True

    for _ in range(max(0, int(relax_steps))):
        next_grid = [[[pt[0], pt[1], pt[2]] for pt in row] for row in grid]
        for i in range(1, n):
            for j in range(1, n):
                if fixed[i][j]:
                    continue
                avg_x = 0.25 * (
                    grid[i - 1][j][0]
                    + grid[i + 1][j][0]
                    + grid[i][j - 1][0]
                    + grid[i][j + 1][0]
                )
                avg_y = 0.25 * (
                    grid[i - 1][j][1]
                    + grid[i + 1][j][1]
                    + grid[i][j - 1][1]
                    + grid[i][j + 1][1]
                )
                avg_z = 0.25 * (
                    grid[i - 1][j][2]
                    + grid[i + 1][j][2]
                    + grid[i][j - 1][2]
                    + grid[i][j + 1][2]
                )
                next_grid[i][j] = [avg_x, avg_y, avg_z]
        grid = next_grid

    vertices = []
    index_map = [[0 for _ in range(n + 1)] for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(n + 1):
            index_map[i][j] = len(vertices)
            pt = grid[i][j]
            vertices.append((float(pt[0]), float(pt[1]), float(pt[2])))

    faces = []
    for i in range(n):
        for j in range(n):
            v00 = index_map[i][j]
            v10 = index_map[i + 1][j]
            v11 = index_map[i + 1][j + 1]
            v01 = index_map[i][j + 1]
            faces.append((v00, v10, v11, v01))

    if mode == MODE_FROM_SELECTION:
        faces = _orient_faces_upward_if_needed(
            vertices, faces, force_flip=flip_normals
        )
    elif flip_normals:
        faces = [tuple(reversed(quad)) for quad in faces]

    return vertices, faces


def _insert_mesh_into_viewport(
    viewport,
    vertices,
    faces,
    create_group=True,
    flip_normals=False,
):
    """Inserts faces into active scene via SnapshotImport, optionally as a Group."""
    qvec_vertices = [
        QVector3D(float(x), float(y), float(z)) for (x, y, z) in vertices
    ]
    in_group = {"value": False}

    def mutate(scene):
        if create_group:
            try:
                from core.group import Group
                from core.scene import Mesh

                grp_mesh = Mesh()
                for quad in faces:
                    loop_positions = [qvec_vertices[idx] for idx in quad]
                    grp_mesh.add_face(loop_positions)

                grp = Group(mesh=grp_mesh, name="SoapBubble")
                if hasattr(scene, "groups") and isinstance(scene.groups, list):
                    scene.groups.append(grp)
                    in_group["value"] = True
                    return
            except Exception:
                pass

        target_mesh = getattr(scene, "loose_mesh", None) or getattr(scene, "mesh", None)
        if target_mesh is None:
            raise RuntimeError(_t("ERR_NO_MESH"))

        for quad in faces:
            loop_positions = [qvec_vertices[idx] for idx in quad]
            target_mesh.add_face(loop_positions)

    viewport.history.execute(SnapshotImport(mutate))

    if hasattr(viewport, "notify_scene_changed"):
        viewport.notify_scene_changed()
    if hasattr(viewport, "update"):
        viewport.update()

    return in_group["value"]


def _face_vertex_objects_and_positions(face):
    """Extracts real Vertex objects from `face.loop` and (x, y, z) coordinates."""
    loop = getattr(face, "loop", None)
    if loop:
        seq = list(loop() if callable(loop) else loop)
        v_objs = []
        pts = []
        for v in seq:
            xyz = _to_xyz(v)
            if xyz is not None:
                v_objs.append(v)
                pts.append(xyz)
        if len(pts) >= 3:
            return v_objs, pts

    for attr in ("vertices", "verts", "points", "pts"):
        if hasattr(face, attr):
            val = getattr(face, attr)
            items = list(val() if callable(val) else val)
            pts = [_to_xyz(p) for p in items]
            pts = [p for p in pts if p is not None]
            if len(pts) >= 3:
                return [None] * len(pts), pts

    return [], []


def _quantize_pt(pt, tol=1e-4):
    return (
        round(pt[0] / tol),
        round(pt[1] / tol),
        round(pt[2] / tol),
    )


def _apply_pressure_to_mesh(mesh, pressure, relax_steps=25):
    """Applies positive/negative normal pressure and returns (upd, tot, deltas)."""
    faces = list(getattr(mesh, "faces", None) or [])
    if not faces:
        raise RuntimeError(_t("ERR_NO_FACES"))

    v_keys = {}
    v_objects = []
    v_initial = []
    v_positions = []
    v_normals = []
    v_neighbors = []
    edge_face_counts = {}

    for face in faces:
        v_objs, pts = _face_vertex_objects_and_positions(face)
        if len(pts) < 3:
            continue
        fn = _compute_face_normal(pts)
        f_idxs = []
        m = len(pts)
        for k in range(m):
            a = pts[k]
            b = pts[(k + 1) % m]
            ka = _quantize_pt(a)
            kb = _quantize_pt(b)
            edge_key = (ka, kb) if ka <= kb else (kb, ka)
            edge_face_counts[edge_key] = edge_face_counts.get(edge_key, 0) + 1

            if ka not in v_keys:
                v_keys[ka] = len(v_positions)
                v_objects.append(v_objs[k] if k < len(v_objs) else None)
                v_initial.append(tuple(a))
                v_positions.append(list(a))
                v_normals.append([0.0, 0.0, 0.0])
                v_neighbors.append(set())
            idx = v_keys[ka]
            f_idxs.append(idx)
            v_normals[idx][0] += fn[0]
            v_normals[idx][1] += fn[1]
            v_normals[idx][2] += fn[2]

        for k in range(len(f_idxs)):
            cur = f_idxs[k]
            nxt = f_idxs[(k + 1) % len(f_idxs)]
            prv = f_idxs[(k - 1) % len(f_idxs)]
            v_neighbors[cur].add(nxt)
            v_neighbors[cur].add(prv)

    if not v_positions:
        raise RuntimeError(_t("ERR_NO_FACES"))

    fixed_keys = set()
    for face in faces:
        _, pts = _face_vertex_objects_and_positions(face)
        m = len(pts)
        for k in range(m):
            a = pts[k]
            b = pts[(k + 1) % m]
            ka = _quantize_pt(a)
            kb = _quantize_pt(b)
            edge_key = (ka, kb) if ka <= kb else (kb, ka)
            if edge_face_counts.get(edge_key, 0) <= 1:
                fixed_keys.add(ka)
                fixed_keys.add(kb)

    key_to_idx = {k: idx for idx, k in enumerate(v_keys.keys())}
    fixed_indices = {key_to_idx[k] for k in fixed_keys if k in key_to_idx}

    free_indices = [i for i in range(len(v_positions)) if i not in fixed_indices]
    if not free_indices:
        free_indices = list(range(len(v_positions)))

    cx = sum(v_positions[i][0] for i in free_indices) / len(free_indices)
    cy = sum(v_positions[i][1] for i in free_indices) / len(free_indices)
    cz = sum(v_positions[i][2] for i in free_indices) / len(free_indices)
    max_d = max(
        [
            _dist3(
                (v_positions[i][0], v_positions[i][1], v_positions[i][2]),
                (cx, cy, cz),
            )
            for i in free_indices
        ]
        + [1e-6]
    )

    updated_count = 0
    for idx in free_indices:
        nx, ny, nz = v_normals[idx]
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen > 1e-9:
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        else:
            nx, ny, nz = 0.0, 0.0, 1.0

        dist_c = _dist3(
            (v_positions[idx][0], v_positions[idx][1], v_positions[idx][2]),
            (cx, cy, cz),
        )
        weight = max(0.25, 1.0 - 0.75 * ((dist_c / max_d) ** 2))
        disp = pressure * weight

        v_positions[idx][0] += nx * disp
        v_positions[idx][1] += ny * disp
        v_positions[idx][2] += nz * disp
        updated_count += 1

    for _ in range(max(0, int(relax_steps))):
        next_pos = [list(p) for p in v_positions]
        for idx in free_indices:
            nbrs = list(v_neighbors[idx])
            if not nbrs:
                continue
            ax = sum(v_positions[nb][0] for nb in nbrs) / len(nbrs)
            ay = sum(v_positions[nb][1] for nb in nbrs) / len(nbrs)
            az = sum(v_positions[nb][2] for nb in nbrs) / len(nbrs)
            next_pos[idx][0] = 0.5 * (v_positions[idx][0] + ax)
            next_pos[idx][1] = 0.5 * (v_positions[idx][1] + ay)
            next_pos[idx][2] = 0.5 * (v_positions[idx][2] + az)
        v_positions = next_pos

    has_move_vertex = hasattr(mesh, "move_vertex") and callable(mesh.move_vertex)
    recorded_deltas = []
    for idx in free_indices:
        v_obj = v_objects[idx]
        if v_obj is None:
            continue
        dx = float(v_positions[idx][0] - v_initial[idx][0])
        dy = float(v_positions[idx][1] - v_initial[idx][1])
        dz = float(v_positions[idx][2] - v_initial[idx][2])
        if abs(dx) < 1e-12 and abs(dy) < 1e-12 and abs(dz) < 1e-12:
            continue
        if has_move_vertex:
            mesh.move_vertex(v_obj, QVector3D(dx, dy, dz))
            recorded_deltas.append((mesh, v_obj, dx, dy, dz))

    return updated_count, len(v_positions), recorded_deltas


def _refresh_viewport_now(viewport):
    sc = getattr(viewport, "scene", None)
    if sc is not None:
        for m in _resolve_pressure_target_meshes(sc):
            if hasattr(m, "note_rewound") and callable(m.note_rewound):
                try:
                    m.note_rewound()
                except Exception:
                    pass
    if hasattr(viewport, "notify_scene_changed") and callable(viewport.notify_scene_changed):
        try:
            viewport.notify_scene_changed()
        except Exception:
            pass
    if hasattr(viewport, "update") and callable(viewport.update):
        try:
            viewport.update()
        except Exception:
            pass
    qapp = QApplication.instance()
    if qapp is not None:
        qapp.processEvents()
        

def _on_apply_bubble_pressure(app):
    """Opens zero-centered pressure dialog with live viewport deformation preview."""
    viewport, window = _resolve_viewport_and_window(app)

    if viewport is None or getattr(viewport, "history", None) is None:
        QMessageBox.warning(window, PLUGIN_NAME, _t("ERR_NO_VIEWPORT"))
        return

    scene = getattr(viewport, "scene", None)
    target_meshes = _resolve_pressure_target_meshes(scene) if scene is not None else []

    # Guarda o deslocamento atualmente aplicado pela prévia: {(id(mesh), id(v_obj)): (mesh, v_obj, dx, dy, dz)}
    active_preview = {}

    def _set_preview_deltas(new_delta_list):
        # 1. Desfaz exatamente o que estava ativo na prévia anterior
        for mesh, v_obj, dx, dy, dz in active_preview.values():
            if hasattr(mesh, "move_vertex") and callable(mesh.move_vertex):
                try:
                    mesh.move_vertex(v_obj, QVector3D(-dx, -dy, -dz))
                except Exception:
                    pass
        active_preview.clear()

        # 2. Aplica os novos deltas da prévia
        for mesh, v_obj, dx, dy, dz in new_delta_list:
            if hasattr(mesh, "move_vertex") and callable(mesh.move_vertex):
                try:
                    mesh.move_vertex(v_obj, QVector3D(dx, dy, dz))
                    active_preview[(id(mesh), id(v_obj))] = (mesh, v_obj, dx, dy, dz)
                except Exception:
                    pass

        _refresh_viewport_now(viewport)

    def _update_preview(pressure_val, relax_val):
        if abs(pressure_val) < 1e-12 or not target_meshes:
            _set_preview_deltas([])
            return
        computed = []
        for mesh in target_meshes:
            if not list(getattr(mesh, "faces", None) or []):
                continue
            try:
                _, _, d = _compute_pressure_deltas(mesh, pressure_val, relax_val)
                computed.extend(d)
            except Exception:
                pass
        _set_preview_deltas(computed)

    strings = _active_strings()
    dlg = BubblePressureDialog(
        parent=window,
        strings=strings,
        on_preview=_update_preview,
    )
    accepted = dlg.exec() == BubblePressureDialog.Accepted

    # Remove a prévia antes de registrar no histórico (ou ao cancelar)
    _set_preview_deltas([])

    if not accepted:
        return

    params = dlg.parametros()
    t0 = time.perf_counter()
    stats = {"updated": 0, "total": 0, "deltas": []}

    def mutate(scene_):
        meshes_now = _resolve_pressure_target_meshes(scene_)
        if not meshes_now:
            raise RuntimeError(_t("ERR_NO_MESH"))

        total_upd = 0
        total_v = 0
        applied_any = False
        all_deltas = []

        for mesh in meshes_now:
            if not list(getattr(mesh, "faces", None) or []):
                continue
            upd, tot, deltas = _compute_pressure_deltas(
                mesh=mesh,
                pressure=params["pressure"],
                relax_steps=params["relax_steps"],
            )
            if hasattr(mesh, "move_vertex") and callable(mesh.move_vertex):
                for m_ref, v_obj, dx, dy, dz in deltas:
                    m_ref.move_vertex(v_obj, QVector3D(dx, dy, dz))
            total_upd += upd
            total_v += tot
            applied_any = True
            all_deltas.extend(deltas)

        if not applied_any:
            raise RuntimeError(_t("ERR_NO_FACES"))

        stats["updated"] = total_upd
        stats["total"] = total_v
        stats["deltas"] = all_deltas

    try:
        viewport.history.execute(SnapshotImport(mutate))
    except Exception as exc:
        QMessageBox.critical(
            window,
            PLUGIN_NAME,
            _t("ERR_PRESSURE_FAILED", error=exc),
        )
        return

    if stats["deltas"]:
        cur_undo_len = len(getattr(viewport.history, "undo_stack", []) or [])
        _PRESSURE_UNDO_STACK.append((cur_undo_len, stats["deltas"]))
        _PRESSURE_REDO_STACK.clear()

    _refresh_viewport_now(viewport)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    ResultDialog(
        pressure=params["pressure"],
        updated_vertices=stats["updated"],
        total_vertices=stats["total"],
        elapsed_ms=elapsed_ms,
        parent=window,
        strings=strings,
    ).exec()
    

def _extract_group_mesh(obj):
    """Returns Mesh object from a Group or entity if available."""
    if obj is None:
        return None
    for attr in ("mesh", "loose_mesh"):
        m = getattr(obj, attr, None)
        if m is not None and hasattr(m, "faces") and hasattr(m, "add_face"):
            return m
    if hasattr(obj, "faces") and hasattr(obj, "add_face"):
        return obj
    return None


def _resolve_pressure_target_meshes(scene):
    """Finds target Mesh objects (prioritizing active/selected/latest groups)."""
    meshes = []
    seen_ids = set()

    def _add_mesh(m):
        if m is not None and id(m) not in seen_ids:
            seen_ids.add(id(m))
            meshes.append(m)

    edit_grp = getattr(scene, "edit_group", None)
    _add_mesh(_extract_group_mesh(edit_grp))

    sel = getattr(scene, "selection", None)
    if sel:
        for item in list(sel):
            gm = _extract_group_mesh(item)
            if gm is not None and getattr(gm, "faces", None):
                _add_mesh(gm)

    groups = getattr(scene, "groups", None)
    if isinstance(groups, (list, tuple)) and groups:
        for grp in reversed(groups):
            gm = _extract_group_mesh(grp)
            if gm is not None and getattr(gm, "faces", None):
                _add_mesh(gm)
                break

    if not meshes:
        loose = getattr(scene, "loose_mesh", None) or getattr(scene, "mesh", None)
        _add_mesh(loose)

    return meshes


def _on_create_soap_bubble(app):
    """Opens creation dialog, reads 3D contour if applicable, and inserts mesh."""
    viewport, window = _resolve_viewport_and_window(app)

    if viewport is None or getattr(viewport, "history", None) is None:
        QMessageBox.warning(window, PLUGIN_NAME, _t("ERR_NO_VIEWPORT"))
        return

    scene = getattr(viewport, "scene", None)
    contour_loop = _extract_contour_from_scene(scene) if scene is not None else None

    strings = _active_strings()
    dlg = SoapBubbleDialog(
        parent=window,
        has_selection=bool(contour_loop and len(contour_loop) >= 3),
        strings=strings,
    )
    if dlg.exec() != SoapBubbleDialog.Accepted:
        return

    params = dlg.parametros()
    mode = params["mode"]

    if mode == MODE_FROM_SELECTION and (not contour_loop or len(contour_loop) < 3):
        QMessageBox.warning(window, PLUGIN_NAME, _t("ERR_NO_CONTOUR"))
        return

    t0 = time.perf_counter()
    vertices, faces = _generate_surface_grid(
        mode=mode,
        radius=params["radius"],
        height=params["height"],
        subdivisions=params["subdivisions"],
        relax_steps=params["relax_steps"],
        contour_loop=contour_loop,
        flip_normals=params["flip_normals"],
    )

    try:
        in_group = _insert_mesh_into_viewport(
            viewport,
            vertices,
            faces,
            create_group=params["create_group"],
            flip_normals=params["flip_normals"],
        )
    except Exception as exc:
        QMessageBox.critical(
            window,
            PLUGIN_NAME,
            _t("ERR_CREATE_FAILED", error=exc),
        )
        return

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    mode_label = _t(
        {
            MODE_FROM_SELECTION: "MODE_FROM_SELECTION",
            MODE_PNEUMATIC: "MODE_PNEUMATIC",
            MODE_HYPER_PARABOLOID: "MODE_HYPER_PARABOLOID",
            MODE_SADDLE: "MODE_SADDLE",
        }.get(mode, mode)
    )

    ResultDialog(
        mode_label=mode_label,
        n_vertices=len(vertices),
        n_faces=len(faces),
        elapsed_ms=elapsed_ms,
        created_in_group=in_group,
        parent=window,
        strings=strings,
    ).exec()


def _apply_deltas_and_refresh(viewport, deltas, sign=1.0):
    """Applies vertex deltas (sign=+1.0 for redo, -1.0 for undo) and refreshes viewport."""
    for mesh, v_obj, dx, dy, dz in deltas:
        if hasattr(mesh, "move_vertex") and callable(mesh.move_vertex):
            try:
                mesh.move_vertex(
                    v_obj,
                    QVector3D(sign * dx, sign * dy, sign * dz),
                )
            except Exception:
                pass

    sc = getattr(viewport, "scene", None)
    if sc is not None:
        for m in _resolve_pressure_target_meshes(sc):
            if hasattr(m, "note_rewound") and callable(m.note_rewound):
                try:
                    m.note_rewound()
                except Exception:
                    pass
    if hasattr(viewport, "notify_scene_changed"):
        viewport.notify_scene_changed()
    if hasattr(viewport, "update"):
        viewport.update()


def _sync_pressure_history(app):
    """Synchronizes vertex deltas for both Undo and Redo actions."""
    global _PRESSURE_UNDO_STACK, _PRESSURE_REDO_STACK
    viewport, _ = _resolve_viewport_and_window(app)
    hist = getattr(viewport, "history", None)
    if hist is None:
        return

    cur_len = len(getattr(hist, "undo_stack", []) or [])

    if _PRESSURE_UNDO_STACK:
        expected_len, deltas = _PRESSURE_UNDO_STACK[-1]
        if cur_len < expected_len:
            _PRESSURE_UNDO_STACK.pop()
            _PRESSURE_REDO_STACK.append((expected_len, deltas))
            _apply_deltas_and_refresh(viewport, reversed(deltas), sign=-1.0)
            return

    if _PRESSURE_REDO_STACK:
        expected_len, deltas = _PRESSURE_REDO_STACK[-1]
        if cur_len >= expected_len:
            _PRESSURE_REDO_STACK.pop()
            _PRESSURE_UNDO_STACK.append((expected_len, deltas))
            _apply_deltas_and_refresh(viewport, deltas, sign=+1.0)


def _compute_pressure_deltas(mesh, pressure, relax_steps=25):
    """Computes vertex displacement deltas without mutating the mesh yet."""
    faces = list(getattr(mesh, "faces", None) or [])
    if not faces:
        raise RuntimeError(_t("ERR_NO_FACES"))

    v_keys = {}
    v_objects = []
    v_initial = []
    v_positions = []
    v_normals = []
    v_neighbors = []
    edge_face_counts = {}

    for face in faces:
        v_objs, pts = _face_vertex_objects_and_positions(face)
        if len(pts) < 3:
            continue
        fn = _compute_face_normal(pts)
        f_idxs = []
        m = len(pts)
        for k in range(m):
            a = pts[k]
            b = pts[(k + 1) % m]
            ka = _quantize_pt(a)
            kb = _quantize_pt(b)
            edge_key = (ka, kb) if ka <= kb else (kb, ka)
            edge_face_counts[edge_key] = edge_face_counts.get(edge_key, 0) + 1

            if ka not in v_keys:
                v_keys[ka] = len(v_positions)
                v_objects.append(v_objs[k] if k < len(v_objs) else None)
                v_initial.append(tuple(a))
                v_positions.append(list(a))
                v_normals.append([0.0, 0.0, 0.0])
                v_neighbors.append(set())
            idx = v_keys[ka]
            f_idxs.append(idx)
            v_normals[idx][0] += fn[0]
            v_normals[idx][1] += fn[1]
            v_normals[idx][2] += fn[2]

        for k in range(len(f_idxs)):
            cur = f_idxs[k]
            nxt = f_idxs[(k + 1) % len(f_idxs)]
            prv = f_idxs[(k - 1) % len(f_idxs)]
            v_neighbors[cur].add(nxt)
            v_neighbors[cur].add(prv)

    if not v_positions:
        raise RuntimeError(_t("ERR_NO_FACES"))

    fixed_keys = set()
    for face in faces:
        _, pts = _face_vertex_objects_and_positions(face)
        m = len(pts)
        for k in range(m):
            a = pts[k]
            b = pts[(k + 1) % m]
            ka = _quantize_pt(a)
            kb = _quantize_pt(b)
            edge_key = (ka, kb) if ka <= kb else (kb, ka)
            if edge_face_counts.get(edge_key, 0) <= 1:
                fixed_keys.add(ka)
                fixed_keys.add(kb)

    key_to_idx = {k: idx for idx, k in enumerate(v_keys.keys())}
    fixed_indices = {key_to_idx[k] for k in fixed_keys if k in key_to_idx}

    free_indices = [i for i in range(len(v_positions)) if i not in fixed_indices]
    if not free_indices:
        free_indices = list(range(len(v_positions)))

    cx = sum(v_positions[i][0] for i in free_indices) / len(free_indices)
    cy = sum(v_positions[i][1] for i in free_indices) / len(free_indices)
    cz = sum(v_positions[i][2] for i in free_indices) / len(free_indices)
    max_d = max(
        [
            _dist3(
                (v_positions[i][0], v_positions[i][1], v_positions[i][2]),
                (cx, cy, cz),
            )
            for i in free_indices
        ]
        + [1e-6]
    )

    updated_count = 0
    for idx in free_indices:
        nx, ny, nz = v_normals[idx]
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen > 1e-9:
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        else:
            nx, ny, nz = 0.0, 0.0, 1.0

        dist_c = _dist3(
            (v_positions[idx][0], v_positions[idx][1], v_positions[idx][2]),
            (cx, cy, cz),
        )
        weight = max(0.25, 1.0 - 0.75 * ((dist_c / max_d) ** 2))
        disp = pressure * weight

        v_positions[idx][0] += nx * disp
        v_positions[idx][1] += ny * disp
        v_positions[idx][2] += nz * disp
        updated_count += 1

    for _ in range(max(0, int(relax_steps))):
        next_pos = [list(p) for p in v_positions]
        for idx in free_indices:
            nbrs = list(v_neighbors[idx])
            if not nbrs:
                continue
            ax = sum(v_positions[nb][0] for nb in nbrs) / len(nbrs)
            ay = sum(v_positions[nb][1] for nb in nbrs) / len(nbrs)
            az = sum(v_positions[nb][2] for nb in nbrs) / len(nbrs)
            next_pos[idx][0] = 0.5 * (v_positions[idx][0] + ax)
            next_pos[idx][1] = 0.5 * (v_positions[idx][1] + ay)
            next_pos[idx][2] = 0.5 * (v_positions[idx][2] + az)
        v_positions = next_pos

    deltas = []
    for idx in free_indices:
        v_obj = v_objects[idx]
        if v_obj is None:
            continue
        dx = float(v_positions[idx][0] - v_initial[idx][0])
        dy = float(v_positions[idx][1] - v_initial[idx][1])
        dz = float(v_positions[idx][2] - v_initial[idx][2])
        if abs(dx) < 1e-12 and abs(dy) < 1e-12 and abs(dz) < 1e-12:
            continue
        deltas.append((mesh, v_obj, dx, dy, dz))

    return updated_count, len(v_positions), deltas


def _apply_raw_deltas(viewport, deltas, sign=1.0):
    """Moves vertices by `sign * delta` and refreshes mesh/viewport."""
    for mesh, v_obj, dx, dy, dz in deltas:
        if hasattr(mesh, "move_vertex") and callable(mesh.move_vertex):
            try:
                mesh.move_vertex(v_obj, QVector3D(sign * dx, sign * dy, sign * dz))
            except Exception:
                pass

    sc = getattr(viewport, "scene", None)
    if sc is not None:
        for m in _resolve_pressure_target_meshes(sc):
            if hasattr(m, "note_rewound") and callable(m.note_rewound):
                try:
                    m.note_rewound()
                except Exception:
                    pass
    if hasattr(viewport, "update"):
        viewport.update()


def setup(app):
    """Plugin entry point called by IngeTrazo during initialization."""
    _, window = _resolve_viewport_and_window(app)
    if window is None:
        return

    toolbar = QToolBar(_t("TOOLBAR_TITLE"), window)
    toolbar.setObjectName(TOOLBAR_OBJECT_NAME)
    toolbar.setWindowTitle(_t("TOOLBAR_TITLE"))

    create_action = QAction(
        _load_icon("igz-soapbubble", window),
        _t("ACTION_CREATE_SURFACE"),
        window,
    )
    create_action.setToolTip(_t("TOOLTIP_CREATE_SURFACE"))
    create_action.triggered.connect(lambda: _on_create_soap_bubble(app))
    toolbar.addAction(create_action)

    pressure_action = QAction(
        _load_icon("igz-soapbubble_pressure", window),
        _t("ACTION_APPLY_PRESSURE"),
        window,
    )
    pressure_action.setToolTip(_t("TOOLTIP_APPLY_PRESSURE"))
    pressure_action.triggered.connect(lambda: _on_apply_bubble_pressure(app))
    toolbar.addAction(pressure_action)

    window.addToolBar(toolbar)

    for act in window.findChildren(QAction):
        txt_low = act.text().strip().lower()
        sc_up = act.shortcut().toString().upper()
        if (
            txt_low in ("undo", "redo")
            or sc_up in ("CTRL+Z", "CTRL+Y", "CTRL+SHIFT+Z")
        ):
            try:
                act.triggered.connect(
                    lambda checked=False, a=app: _sync_pressure_history(a)
                )
            except Exception:
                pass