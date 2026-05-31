# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

---

## [1.0.0] - 2026-05-31

### Added
- 27-anchor system (MIN / CENTER / MAX per axis; 3×3×3 = 27 combinations)
- Viewport BBox wireframe gizmo with 27 anchor dot markers
- Real-time preview with cache-based non-destructive rollback
- Apply / Confirm / Cancel operators
- Scene unit integration (metric, imperial, none)
- Per-axis lock (X / Y / Z independent locking)
- Aspect ratio synchronisation
- Dimension input mode and scale factor input mode
- Collection target selection with automatic bounding box measurement
- GPU-accelerated drawing handler for viewport overlay
- Property update engine with live preview synchronisation
- Multi-object scaling with anchor-fixed position correction
