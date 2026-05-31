# DH Collection Scale

Non-destructive collection-based scaling tool.

---

## Features

- **Collection-based scaling** — Scale all objects in a collection as a single unit
- **27 Anchor Points** — MIN / CENTER / MAX per axis (3×3×3 = 27 combinations)
- **Real-time Viewport Preview** — See changes instantly before applying
- **Scene unit support** — Automatic unit conversion (metric, imperial, none)
- **Aspect ratio lock** — Maintain proportions across axes
- **Per-axis lock** — Independently lock X, Y, or Z

---

## Compatibility

Blender 3.x / 4.x / 5.x

---

## Installation

1. Download `DH_Collection_Scale.py`
2. Open Blender
3. Go to: `Edit → Preferences → Add-ons`
4. Click **Install**
5. Select `DH_Collection_Scale.py`
6. Enable the add-on

---

## Usage

### Workflow

1. Select or create a **Collection** containing the objects you want to scale
2. Open the Sidebar (`N`) → **DH Tools** → **Collection Scale**
3. Pick a target collection and click **Measure** to calculate the bounding box
4. Set your scale values or target dimensions
5. (Optional) Adjust the **anchor point** — 27 positions across the bounding box
6. (Optional) Enable **aspect ratio lock** and **per-axis locks**
7. Click **Preview** to see the result in the viewport
8. Click **Apply** to confirm or **Cancel** to revert

### Anchor System

The anchor point determines which corner/face/edge of the bounding box stays fixed during scaling.

| Axis | Options |
|------|---------|
| X    | MIN / CENTER / MAX |
| Y    | MIN / CENTER / MAX |
| Z    | MIN / CENTER / MAX |

3 × 3 × 3 = **27 anchor points** in total. By default the center (CENTER, CENTER, CENTER) is selected.

### Preview / Apply / Cancel

- **Preview** — Applies the current scale to objects, caching original transforms for non-destructive rollback
- **Apply (Confirm)** — Commits the current preview state and re-measures the bounding box
- **Cancel** — Restores all objects to their original positions and scales

---

## Location

```
3D Viewport
 └ Sidebar (N)
    └ DH Tools
       └ Collection Scale
```

---

## License

This project is licensed under the MIT License.
See [LICENSE](LICENSE).

---

## Author

Dahi64

## Changelog

See [CHANGELOG.md](CHANGELOG.md)
