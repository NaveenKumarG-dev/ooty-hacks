# FIRELINE — Desktop UI Design System (Phase 10.6.2)

## 1. Visual Identity
- **Theme:** Dark geospatial intelligence (`color-scheme: dark`).
- **Primary canvas:** `--bg: #09111c`
- **Elevated shell / panel:** `--bg-elev: #0e1825`
- **Surface card:** `--surface: #121f2e`, nested input/strip: `--surface-2: #0c1521`
- **Borders:** `--border: #253547`, subtle divider: `--border-subtle: #1c2c3d`
- **Text:** `--text: #f3f6fa`, secondary `--text-2: #c9d6e5`, muted `--muted: #9eadc1`
- **Brand accent:** `--accent: #ff804a`, primary button `--accent-strong: #ff7942`
- **Semantic tokens:** `--ok: #49dfb3`, `--warn: #ffd670`, `--bad: #ff7b7b`, `--focus: #6ae7d6`
- **Typography:** `Manrope Variable` (UI) + `JetBrains Mono Variable` (`font-variant-numeric: tabular-nums` on KPIs, coordinates, areas, probabilities, resource totals, and scientific tables).

## 2. Spacing & Radius Scale
- **Spacing tokens:** `--sp-1: 4px`, `--sp-2: 8px`, `--sp-3: 12px`, `--sp-4: 16px`, `--sp-5: 20px`, `--sp-6: 24px`, `--sp-8: 32px`
- **Grid gap:** `--gap: 16px`
- **Border radii:** `--r-sm: 6px`, `--r-md: 9px`, `--r-lg: 14px`

## 3. Application Shell (Desktop & Laptop)
- **Sidebar (`--rail`):** Reduced from `216px` to `200px` for additional map width on `1366×768` and `1440×900` laptops. Compact nav padding (`11px 12px`) and bottom-aligned connection/settings bar.
- **Main content:** `max-width: none` with `padding: 20px clamp(20px, 2vw, 30px) 18px`, maximizing horizontal workspace utilization at `1920×1080`.
- **Page header:** Standardized `clamp(24px, 2vw, 30px)` bold title, crisp inline metadata subtitle, `margin-bottom: 16px`, and consistent `40px` primary action buttons.

## 4. Layout & Viewport Sizing Rules
- Use `minmax(0, 1fr)`, `min-width: 0`, and `min-height: 0` inside CSS Grid/Flex workspaces to prevent horizontal overflow (`0` overflows across all 66 captures).
- Replace fixed container caps (e.g., CONTAIN `max-height: 540px`) with viewport-aware `clamp(min, calc(100vh - offset), max)` dimensions.
- Right-hand informational stacks (e.g., BLACKOUT `.bo-right-stack`) use vertical flex stacking (`align-self: start`) so short cards never stretch artificially with empty void.
- Scientific map/image containers preserve exact native aspect ratio (`aspect-ratio: width / height`, `object-fit: contain`) with zero distortion or cropping.

## 5. Standardized States & Interaction
- Focus rings: `2px solid #6ae7d6` (`outline-offset: 2px`).
- Tabular numeric alignment across all KPI strips, progression tables, conservation ledgers, sensor reliability tables, and U1–U6 fleet tables.
- Disconnected-backend fallback cards (CONTAIN, BLACKOUT) use a standardized 3-column structured card (`Unavailable` / `Why` / `Next step`) plus exact copyable launch command and left-aligned heading icon.
