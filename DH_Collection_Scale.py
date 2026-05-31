bl_info = {
    "name": "DH Collection Scale",
    "author": "Dahi64",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar > DH_Tools",
    "description": "Non-destructive collection-based scaling with 27-anchor system",
    "category": "Object",
}

import bpy
from mathutils import Vector, Matrix
import gpu
from gpu_extras.batch import batch_for_shader



def fmt_len(value):
    """Format length value respecting scene unit settings."""
    us = bpy.context.scene.unit_settings
    sys = us.system
    if sys == 'NONE':
        return f"{value:.2f}"
    val_m = value * us.scale_length  # BU → meters

    if sys == 'METRIC':
        u = us.length_unit
        if u == 'MILLIMETERS':
            return f"{val_m * 1000:.2f} mm"
        elif u == 'CENTIMETERS':
            return f"{val_m * 100:.2f} cm"
        elif u == 'KILOMETERS':
            return f"{val_m / 1000:.4f} km"
        elif u == 'METERS':
            return f"{val_m:.2f} m"
        return bpy.utils.units.to_string('METRIC', 'LENGTH', val_m, precision=2)

    if sys == 'IMPERIAL':
        u = us.length_unit
        if u == 'INCHES':
            return f"{val_m / 0.0254:.2f} in"
        elif u == 'FEET':
            return f"{val_m / 0.3048:.2f} ft"
        return bpy.utils.units.to_string('IMPERIAL', 'LENGTH', val_m, precision=2)

    return f"{value:.2f}"


def fmt_vec(v):
    """Format a 3D vector with scene units."""
    return f"{fmt_len(v[0])}, {fmt_len(v[1])}, {fmt_len(v[2])}"

# ============================================================
# 1. Bounding Box Engine
# ============================================================
def get_collection_bbox(collection):
    """Returns (min_co, max_co, size) in world space."""
    if not collection or not collection.objects:
        z = Vector((0, 0, 0))
        return z, Vector((1, 1, 1)), Vector((1, 1, 1))
    mn = Vector((1e10,) * 3)
    mx = Vector((-1e10,) * 3)
    for obj in collection.objects:
        if not hasattr(obj, "bound_box") or not hasattr(obj, "matrix_world"):
            continue
        try:
            bb = obj.bound_box
            mw = obj.matrix_world
        except Exception:
            continue
        for c in [mw @ Vector(c) for c in bb]:
            for i in range(3):
                mn[i] = min(mn[i], c[i])
                mx[i] = max(mx[i], c[i])
    dims = mx - mn
    return mn, mx, Vector((max(d, 0.001) for d in dims))


# ============================================================
# 2. Anchor Engine
# ============================================================
ANCHOR_ITEMS = [
    ('MIN', 'Min', 'Minimum'),
    ('CENTER', 'Center', 'Center'),
    ('MAX', 'Max', 'Maximum'),
]

def anchor_coord(anchor, bmin, bmax, axis):
    if anchor == 'MIN':
        return bmin[axis]
    if anchor == 'MAX':
        return bmax[axis]
    return (bmin[axis] + bmax[axis]) / 2

def get_anchor_position(bmin, bmax, ax, ay, az):
    return Vector((
        anchor_coord(ax, bmin, bmax, 0),
        anchor_coord(ay, bmin, bmax, 1),
        anchor_coord(az, bmin, bmax, 2),
    ))


# ============================================================
# 3. Viewport Gizmo – BBox Wireframe & Anchor Dots
# ============================================================
# Cube corners in local [-1..1] for wireframe edges
CUBE_CORNERS = [
    (-1, -1, -1), (1, -1, -1), (-1, 1, -1), (1, 1, -1),
    (-1, -1, 1),  (1, -1, 1),  (-1, 1, 1),  (1, 1, 1),
]
CUBE_EDGES = [
    (0, 1), (1, 3), (3, 2), (2, 0),
    (4, 5), (5, 7), (7, 6), (6, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
]


def get_27_positions(bmin, bmax):
    """Return (positions, indices) for all 27 anchors in 3×3×3 grid."""
    xs = [bmin[0], (bmin[0] + bmax[0]) / 2, bmax[0]]
    ys = [bmin[1], (bmin[1] + bmax[1]) / 2, bmax[1]]
    zs = [bmin[2], (bmin[2] + bmax[2]) / 2, bmax[2]]
    positions = []
    for x in xs:
        for y in ys:
            for z in zs:
                positions.append(Vector((x, y, z)))
    return positions


def get_selected_anchor_index(props):
    """Return the flat index (0-26) matching current anchor_x/y/z."""
    names = ['MIN', 'CENTER', 'MAX']
    try:
        xi = names.index(props.anchor_x)
        yi = names.index(props.anchor_y)
        zi = names.index(props.anchor_z)
        return xi * 9 + yi * 3 + zi
    except ValueError:
        return 13  # default CENTER


# GPU draw handler
_draw_handle = None

def draw_bbox_callback():
    props = bpy.context.scene.dh_scale_root_props
    bmin = props.bbox_min
    bmax = props.bbox_max
    if not bmin or not bmax:
        return
    if all(bmin[i] == 0 and bmax[i] == 0 for i in range(3)):
        return

    center = (bmin + bmax) / 2
    half = (bmax - bmin) / 2
    verts = [center + Vector(c) * half for c in CUBE_CORNERS]
    edges = [(verts[i], verts[j]) for i, j in CUBE_EDGES]

    shader = gpu.shader.from_builtin('3D_UNIFORM_COLOR')
    edge_verts = []
    for a, b in edges:
        edge_verts.extend([a, b])
    batch = batch_for_shader(shader, 'LINES', {"pos": edge_verts})
    gpu.state.line_width_set(2)
    shader.bind()
    shader.uniform_float("color", (0.9, 0.5, 0.1, 1.0))
    batch.draw(shader)
    gpu.state.line_width_set(1)

    positions = get_27_positions(bmin, bmax)
    sel_idx = get_selected_anchor_index(props)

    gpu.state.point_size_set(8)
    for i, pos in enumerate(positions):
        batch = batch_for_shader(shader, 'POINTS', {"pos": [pos]})
        if i == sel_idx:
            shader.uniform_float("color", (0.2, 1.0, 0.2, 1.0))
        else:
            shader.uniform_float("color", (1.0, 1.0, 0.0, 0.9))
        batch.draw(shader)
    gpu.state.point_size_set(1)


def add_draw_handler():
    global _draw_handle
    if _draw_handle is None:
        _draw_handle = bpy.types.SpaceView3D.draw_handler_add(
            draw_bbox_callback, (), 'WINDOW', 'POST_VIEW')

def remove_draw_handler():
    global _draw_handle
    if _draw_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handle, 'WINDOW')
        _draw_handle = None


# ============================================================
# 4. Transform Cache (preview support)
# ============================================================
_preview_cache = {}  # {obj_name: (location, scale)}

def cache_originals(collection):
    _preview_cache.clear()
    for obj in collection.objects:
        if hasattr(obj, "scale"):
            _preview_cache[obj.name] = (
                Vector(obj.location),
                Vector(obj.scale),
            )

def restore_originals(collection):
    for obj in collection.objects:
        if obj.name in _preview_cache:
            loc, sca = _preview_cache[obj.name]
            obj.location = loc
            obj.scale = sca
    _preview_cache.clear()

def apply_scale_to_objects(collection, factors, anchor_pos):
    """Scale objects with anchor fix."""
    for obj in collection.objects:
        if not hasattr(obj, "scale"):
            continue
        offset = obj.location - anchor_pos
        obj.scale = Vector((
            obj.scale[0] * factors[0],
            obj.scale[1] * factors[1],
            obj.scale[2] * factors[2],
        ))
        obj.location = anchor_pos + Vector((
            offset[0] * factors[0],
            offset[1] * factors[1],
            offset[2] * factors[2],
        ))


# ============================================================
# 4. Property Update (value sync)
# ============================================================
def update_sync(self, context):
    props = context.scene.dh_scale_root_props
    if props.is_updating:
        return
    props.is_updating = True
    try:
        lock = [props.lock_x, props.lock_y, props.lock_z]
        t = list(props.target_size)
        s = list(props.scale_vec)
        cur = list(props.current_size)

        if props.input_mode == 'DIMENSION':
            if props.keep_aspect_ratio and any(c != 0 for c in cur):
                prev = list(props.prev_target)
                delta = [abs(t[i] - prev[i]) if not lock[i] else -1 for i in range(3)]
                main = delta.index(max(delta)) if max(delta) > 1e-8 else next((i for i, l in enumerate(lock) if not l), 0)
                ratio = t[main] / max(cur[main], 0.001)
                for i in range(3):
                    if i != main and not lock[i]:
                        t[i] = cur[i] * ratio
                props.target_size = t
            for i in range(3):
                s[i] = t[i] / max(cur[i], 0.001)
            props.scale_vec = s
            props.prev_target = list(t)
            props.prev_scale = list(s)

        else:
            if props.keep_aspect_ratio:
                prev = list(props.prev_scale)
                delta = [abs(s[i] - prev[i]) if not lock[i] else -1 for i in range(3)]
                main = delta.index(max(delta)) if max(delta) > 1e-8 else next((i for i, l in enumerate(lock) if not l), 0)
                for i in range(3):
                    if i != main and not lock[i]:
                        s[i] = s[main]
                props.scale_vec = s
            for i in range(3):
                t[i] = cur[i] * s[i]
            props.target_size = t
            props.prev_scale = list(s)
            props.prev_target = list(t)

        # Live preview: re-apply transforms from original state
        if props.is_previewing and props.target_collection and hasattr(props, 'bbox_min'):
            col = props.target_collection
            factors = []
            for i in range(3):
                if lock[i]:
                    factors.append(1.0)
                elif props.input_mode == 'DIMENSION':
                    factors.append(t[i] / max(cur[i], 0.001))
                else:
                    factors.append(s[i])
            bmin = props.bbox_min
            bmax = props.bbox_max
            anchor = get_anchor_position(bmin, bmax, props.anchor_x, props.anchor_y, props.anchor_z)
            restore_originals(col)  # always restore to original before applying
            apply_scale_to_objects(col, factors, anchor)
            # keep original cache intact (do NOT re-cache)

        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()
    finally:
        props.is_updating = False


# ============================================================
# 5. Property Group
# ============================================================
class DHScaleRootProperties(bpy.types.PropertyGroup):
    is_updating: bpy.props.BoolProperty(default=False)
    target_collection: bpy.props.PointerProperty(type=bpy.types.Collection, name="ターゲットコレクション")
    input_mode: bpy.props.EnumProperty(
        items=[('SCALE', 'スケール', ''), ('DIMENSION', '寸法', '')], name="モード")
    current_size: bpy.props.FloatVectorProperty(name="現在の寸法", size=3, unit='LENGTH')
    target_size: bpy.props.FloatVectorProperty(
        name="ターゲット寸法", size=3, unit='LENGTH', update=update_sync)
    scale_vec: bpy.props.FloatVectorProperty(
        name="スケール", size=3, default=(1.0, 1.0, 1.0), update=update_sync)
    keep_aspect_ratio: bpy.props.BoolProperty(name="比率を維持", default=True)
    lock_x: bpy.props.BoolProperty(name="X固定")
    lock_y: bpy.props.BoolProperty(name="Y固定")
    lock_z: bpy.props.BoolProperty(name="Z固定")
    prev_target: bpy.props.FloatVectorProperty(size=3, unit='LENGTH')
    prev_scale: bpy.props.FloatVectorProperty(size=3)
    # V3: Anchor
    anchor_x: bpy.props.EnumProperty(items=ANCHOR_ITEMS, name="X", default='CENTER')
    anchor_y: bpy.props.EnumProperty(items=ANCHOR_ITEMS, name="Y", default='CENTER')
    anchor_z: bpy.props.EnumProperty(items=ANCHOR_ITEMS, name="Z", default='CENTER')
    # V3: Preview state
    is_previewing: bpy.props.BoolProperty(default=False)
    bbox_min: bpy.props.FloatVectorProperty(size=3, unit='LENGTH')
    bbox_max: bpy.props.FloatVectorProperty(size=3, unit='LENGTH')


# ============================================================
# 6. Operators
# ============================================================
class DHSCALEROOT_OT_measure(bpy.types.Operator):
    bl_idname = "dhscaleroot.measure"
    bl_label = "寸法を計測"
    def execute(self, context):
        props = context.scene.dh_scale_root_props
        col = props.target_collection
        if not col or not hasattr(col, "objects"):
            self.report({'WARNING'}, "コレクションが選択されていません")
            return {'CANCELLED'}
        bmin, bmax, size = get_collection_bbox(col)
        props.is_updating = True
        props.current_size = size
        props.target_size = size
        props.scale_vec = (1.0, 1.0, 1.0)
        props.prev_target = list(size)
        props.prev_scale = [1.0, 1.0, 1.0]
        props.bbox_min = bmin
        props.bbox_max = bmax
        props.is_updating = False
        self.report({'INFO'}, f"寸法: {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f}")
        return {'FINISHED'}


class DHSCALEROOT_OT_apply_scale(bpy.types.Operator):
    bl_idname = "dhscaleroot.apply_scale"
    bl_label = "スケールを適用"
    def execute(self, context):
        props = context.scene.dh_scale_root_props
        col = props.target_collection
        if not col or not hasattr(col, "objects"):
            self.report({'WARNING'}, "コレクションが選択されていません")
            return {'CANCELLED'}
        lock = [props.lock_x, props.lock_y, props.lock_z]
        cur = list(props.current_size)
        factors = []
        for i in range(3):
            if lock[i]:
                factors.append(1.0)
            elif props.input_mode == 'DIMENSION':
                factors.append(props.target_size[i] / max(cur[i], 0.001))
            else:
                factors.append(props.scale_vec[i])
        anchor = get_anchor_position(
            props.bbox_min, props.bbox_max,
            props.anchor_x, props.anchor_y, props.anchor_z)
        apply_scale_to_objects(col, factors, anchor)
        # Exit preview if active
        if props.is_previewing:
            props.is_previewing = False
            _preview_cache.clear()
        bpy.ops.dhscaleroot.measure()
        return {'FINISHED'}


class DHSCALEROOT_OT_preview(bpy.types.Operator):
    bl_idname = "dhscaleroot.preview"
    bl_label = "プレビュー"
    bl_description = "現在の設定でプレビューを表示"
    def execute(self, context):
        props = context.scene.dh_scale_root_props
        col = props.target_collection
        if not col or not hasattr(col, "objects"):
            self.report({'WARNING'}, "コレクションが選択されていません")
            return {'CANCELLED'}
        lock = [props.lock_x, props.lock_y, props.lock_z]
        cur = list(props.current_size)
        factors = []
        for i in range(3):
            if lock[i]:
                factors.append(1.0)
            elif props.input_mode == 'DIMENSION':
                factors.append(props.target_size[i] / max(cur[i], 0.001))
            else:
                factors.append(props.scale_vec[i])
        anchor = get_anchor_position(
            props.bbox_min, props.bbox_max,
            props.anchor_x, props.anchor_y, props.anchor_z)
        cache_originals(col)
        apply_scale_to_objects(col, factors, anchor)
        props.is_previewing = True
        return {'FINISHED'}


class DHSCALEROOT_OT_confirm(bpy.types.Operator):
    bl_idname = "dhscaleroot.confirm"
    bl_label = "適用"
    bl_description = "プレビューを確定"
    def execute(self, context):
        props = context.scene.dh_scale_root_props
        if props.is_previewing:
            props.is_previewing = False
            _preview_cache.clear()
            bpy.ops.dhscaleroot.measure()
        return {'FINISHED'}


class DHSCALEROOT_OT_cancel(bpy.types.Operator):
    bl_idname = "dhscaleroot.cancel"
    bl_label = "キャンセル"
    bl_description = "プレビュー前の状態に戻す"
    def execute(self, context):
        props = context.scene.dh_scale_root_props
        col = props.target_collection
        if props.is_previewing and col:
            restore_originals(col)
            props.is_previewing = False
        return {'FINISHED'}


# ============================================================
# 8. UI
# ============================================================
class VIEW3D_PT_dh_scale_root(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'DH_Tools'
    bl_label = 'Collection Scale'
    def draw(self, context):
        layout = self.layout
        props = context.scene.dh_scale_root_props
        p = props  # shorthand

        # -- Collection & Measure
        layout.prop(p, "target_collection")
        layout.operator("dhscaleroot.measure")

        # -- Current Size (scene-unit-aware)
        cur = p.current_size
        layout.label(text=f"現在の寸法: {fmt_vec(cur)}")

        # -- Mode
        layout.prop(p, "input_mode", expand=True)

        # -- Anchor Selector
        box = layout.box()
        box.label(text="Anchor Point", icon='PIVOT_CURSOR')
        for axis, key in [("X", "anchor_x"), ("Y", "anchor_y"), ("Z", "anchor_z")]:
            r = box.row(align=True)
            r.label(text=axis)
            r.prop(p, key, expand=True)
        # -- Aspect Ratio & Axis Locks
        box = layout.box()
        box.prop(p, "keep_aspect_ratio")
        r = box.row(align=True)
        r.prop(p, "lock_x"); r.prop(p, "lock_y"); r.prop(p, "lock_z")

        # -- Value fields
        prop_name = "target_size" if p.input_mode == 'DIMENSION' else "scale_vec"
        locks = [p.lock_x, p.lock_y, p.lock_z]
        sp = layout.split(factor=1/3)
        for i in range(3):
            col = sp.column(align=True)
            col.enabled = not locks[i]
            col.prop(p, prop_name, index=i, text=["X", "Y", "Z"][i], slider=False)

        # -- Preview / Apply / Cancel
        if p.is_previewing:
            r = layout.row(align=True)
            r.operator("dhscaleroot.confirm", icon='CHECKMARK')
            r.operator("dhscaleroot.cancel", icon='X')
        else:
            r = layout.row(align=True)
            r.operator("dhscaleroot.preview", icon='PLAY')
            r.operator("dhscaleroot.apply_scale", icon='CHECKBOX_HLT')


# ============================================================
# 8. Registration
# ============================================================
classes = (
    DHScaleRootProperties,
    DHSCALEROOT_OT_measure,
    DHSCALEROOT_OT_apply_scale,
    DHSCALEROOT_OT_preview,
    DHSCALEROOT_OT_confirm,
    DHSCALEROOT_OT_cancel,
    VIEW3D_PT_dh_scale_root,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.dh_scale_root_props = bpy.props.PointerProperty(type=DHScaleRootProperties)
    add_draw_handler()

def unregister():
    remove_draw_handler()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    if hasattr(bpy.types.Scene, "dh_scale_root_props"):
        del bpy.types.Scene.dh_scale_root_props

if __name__ == "__main__":
    try:
        unregister()
    except Exception:
        pass
    register()
