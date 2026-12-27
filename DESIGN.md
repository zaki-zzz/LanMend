---
schema: zaki-zzz/design-md@1
system: zaki-zzz-instrument-v1
posture: local-first-resilient-transfer
tokens:
  --zz-bg-stone: "#f6f7f4"
  --zz-surface: "#ffffff"
  --zz-surface-muted: "#edf1ed"
  --zz-pine: "#142f2d"
  --zz-obsidian: "#0f1716"
  --zz-ink: "#142825"
  --zz-ink-muted: "#4b5e58"
  --zz-lime: "#d6eb83"
  --zz-accent-ink: "#155e4b"
  --zz-forest-ink: "#2d6a4f"
  --zz-fault-ink: "#932d09"
  --zz-border: "#cdd7d0"
  --zz-border-strong: "#9db0a5"
  --zz-focus: "#0052a6"
radii:
  sm: "6px"
  md: "8px"
  lg: "12px"
shadows:
  cast_blur: "none"
typography:
  sans: 'system-ui, -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'
  mono: '"JetBrains Mono", "IBM Plex Mono", Consolas, ui-monospace, monospace'
  cjk_enhancement: "text-autospace: normal; text-spacing-trim: space-first"
  numeric: "font-variant-numeric: tabular-nums"
omitted:
  - marketing-hero-carousels
  - blurred-drop-shadows
  - decorative-purple-neon-gradients
---

# LanMend Engineering & Interface Contract

> Concise machine-and-human design contract (`<= 110` lines) aligned with the `zaki-zzz` research lab identity.

## 1. Five-Layer Instrument Architecture
1. **01 Zero-Backend Substrate**: Browser-local SHA-256 block verification, parity healing, and LAN transfer receipts without cloud relays.
2. **02 ISA-101 Visual Silence**: Neutral stone (`#f6f7f4`) page canvas and Deep Pine (`#142f2d`) interactive consoles. Normal states stay quiet; `#d6eb83` Lime and semantic amber/rust highlight active blocks, verified savings, or corrupted ranges.
3. **03 Swiss Cartographic Hierarchy**: Zero blurred cast shadows (`box-shadow` blur `0px`). Use `1px` borders (`#cdd7d0`) and crisp radii (`6px` / `8px` / `12px`).
4. **04 Native CJK & Tabular Precision**: Progressive `text-autospace: normal; text-spacing-trim: space-first`. Chinese headings (`:lang(zh)`) use `letter-spacing: 0` (no squeezed negative tracking). All byte counters, block offsets, and SHA-256 digests use `tabular-nums`.
5. **05 Hard Artifact Boundaries**: Pre-generated Beta 6 standalone rescue archives (`rescue/windows.html`, `rescue/macos.html`, `rescue/linux.html`) have pinned SHA-256 hashes and byte sizes; rebuild `repair/index.html` via `python repair/build.py` whenever `repair/style.css` changes.

## 2. WCAG 2.1 + APCA Contrast Rules
- **Forbidden**: `#d6eb83` foreground ink on white or stone (`1.22:1–1.31:1`).
- **Required**: `#d6eb83` fill with `#142f2d` ink (`10.90:1` AAA, Lc `83.3`), or `#d6eb83` signal ink on `#142f2d` dark console (`10.90:1` AAA). Light-surface green links/accents use `#155e4b` / `#086558` (`>= 6.8:1` AA–AAA).
