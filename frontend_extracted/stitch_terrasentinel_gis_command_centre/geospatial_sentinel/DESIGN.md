---
name: Geospatial Sentinel
colors:
  surface: '#f7fafd'
  surface-dim: '#d7dadd'
  surface-bright: '#f7fafd'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f1f4f7'
  surface-container: '#ebeef1'
  surface-container-high: '#e5e8eb'
  surface-container-highest: '#e0e3e6'
  on-surface: '#181c1e'
  on-surface-variant: '#44474d'
  inverse-surface: '#2d3133'
  inverse-on-surface: '#eef1f4'
  outline: '#74777d'
  outline-variant: '#c4c6cd'
  surface-tint: '#4e6078'
  primary: '#000e20'
  on-primary: '#ffffff'
  primary-container: '#11243a'
  on-primary-container: '#7a8ca6'
  inverse-primary: '#b5c8e4'
  secondary: '#006a61'
  on-secondary: '#ffffff'
  secondary-container: '#86f2e4'
  on-secondary-container: '#006f66'
  tertiary: '#000f18'
  on-tertiary: '#ffffff'
  tertiary-container: '#002637'
  on-tertiary-container: '#0094c8'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d3e4ff'
  primary-fixed-dim: '#b5c8e4'
  on-primary-fixed: '#081c32'
  on-primary-fixed-variant: '#364860'
  secondary-fixed: '#89f5e7'
  secondary-fixed-dim: '#6bd8cb'
  on-secondary-fixed: '#00201d'
  on-secondary-fixed-variant: '#005049'
  tertiary-fixed: '#c4e7ff'
  tertiary-fixed-dim: '#7bd0ff'
  on-tertiary-fixed: '#001e2c'
  on-tertiary-fixed-variant: '#004c69'
  background: '#f7fafd'
  on-background: '#181c1e'
  surface-variant: '#e0e3e6'
typography:
  headline-xl:
    fontFamily: Inter
    fontSize: 36px
    fontWeight: '700'
    lineHeight: 44px
  headline-xl-mobile:
    fontFamily: Inter
    fontSize: 28px
    fontWeight: '700'
    lineHeight: 36px
  headline-lg:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  headline-sm:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  title-md:
    fontFamily: Inter
    fontSize: 15px
    fontWeight: '600'
    lineHeight: 20px
  body-lg:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  label-code:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
  label-telemetry-micro:
    fontFamily: JetBrains Mono
    fontSize: 10px
    fontWeight: '600'
    lineHeight: 12px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-dense: 0.5rem
  margin: 1.5rem
  margin-mobile: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 0.75rem
  space-lg: 1rem
  space-xl: 1.5rem
---

## Brand & Style

This design system serves an institutional mission-critical geospatial command center monitoring geological hazards across complex terrain. The visual identity bridges authoritative government infrastructure, high-fidelity satellite analytics, and high-velocity disaster response operations.

The aesthetic fuses modern enterprise SaaS clarity with specialized GIS workstation utility. Chrome and structural navigation utilize deep, commanding naval tones to anchor the environment, while core analytical canvases and dashboard surfaces remain crisp, bright, and legible under high-stress daylight operations. Visual weight is communicated through rigorous layout alignment, dense typographic hierarchy, precise vector iconography, and semantic telemetry badges rather than decorative flourishes.

## Colors

The system uses a calibrated dual-environment strategy: high-authority deep slate chrome frames a crisp, high-contrast light workspace for dense analytical reads.

### Roles & Structural Tokens
- **Command Chrome (`#0F1E2E`)**: Reserved for high-level global headers, toolbars, and global map projection tool racks.
- **Primary Navy (`#11243A`)**: Structural borders, high-emphasis text, primary operational toggles, and base brand elements.
- **Secondary Navy (`#1B3552`)**: Contextual sub-bars, pane headers, and secondary grouping containers.
- **Workspace Background (`#F4F7FA`)**: The primary canvas background for non-map analytic grids and telemetry matrices.
- **Surface Clean (`#FFFFFF`)**: Metric cards, floating GIS controls, data tables, and overlay inspectors.
- **Subtle Divider (`#E2E8F0`)**: Crisp 1px structural framing across cards, table cells, and dock panels.
- **Brand Teal (`#0D9488`)**: Analytical focal points, active state indicators, telemetry streams, and geospatial query selections.
- **Accent Cyan (`#38BDF8`)**: Real-time sensor pulses, crosshairs, active coordinate markers, and synthetic aperture radar (SAR) scan indicators.

### Semantic Telemetry & Alert Levels
Alert states supersede standard brand color roles and must never be muted or mixed:
- **Low (`#10B981`)**: Stable terrain parameters, nominal rainfall thresholds.
- **Moderate (`#F59E0B`)**: Alert advisory, soil moisture saturation warning.
- **High (`#F97316`)**: Pre-failure displacement detected, evacuation staging.
- **Critical (`#EF4444`)**: Imminent or active landslide event, emergency siren state.
- **Unknown / Stale (`#94A3B8`)**: Inactive telemetry, cloud-obscured optical pass, or offline sensor nodes.

### Telemetry Badges
- **CONNECTED**: Base `#10B981` with 12% tint background.
- **STALE**: Base `#F59E0B` with 12% tint background.
- **NOT CONFIGURED**: Base `#94A3B8` with 12% tint background.
- **RESEARCH ONLY**: `#8B5CF6` (or `#0D9488` for spatial layers).
- **DEMO DATA**: `#6366F1` with explicit border demarcation.

## Typography

The typographical engine separates situational prose from empirical machine telemetry:

1. **Standard Interface (`Inter`)**: Controls all headers, structural panel titles, instructions, and narrative assessment reports. Set with neutral, slightly negative tracking at large sizes (`-0.015em`) for a dense, engineered aesthetic.
2. **Telemetry & Coordinate Data (`JetBrains Mono`)**: Strict requirement for latitude/longitude readouts, UTM coordinates, sensor timestamps, displacement metrics (e.g., `mm/day`), and hardware device identifiers. This prevents visual shifting during live web-socket data streaming.

### Tabular Formatting
All numerical data displayed inside analytical grids, data tables, and elevation scales must enforce tabular figures (`font-variant-numeric: tabular-nums`) to preserve optical alignment along decimals.

## Layout & Spacing

The command center uses a strict screen-constrained application shell:
- **Global Header**: Fixed 48px height, solid `#0F1E2E` bar across full viewport width.
- **GIS Layout Engine**: 100vh split-pane architecture. Map canvas operates as an infinite canvas viewport bounded by collapsible side inspectors (left: Layer Hierarchy & Sensors, 320px; right: Risk Assessment & Alert Broadcast, 380px).
- **Dashboard & Table Layouts**: Fluid 12-column grid utilizing `gutter` (16px) for standard reports and `gutter-dense` (8px) for compact sensor telemetry matrices.
- **Responsive Adaptations**:
  - Below 1024px: Side panels collapse into off-canvas sheets accessible via persistent HUD tool buttons.
  - Below 768px: Map canvas locks to a 16:9 contextual viewer; tabular sensor matrices transition to prioritized single-column stacked telemetry cards with `margin-mobile` (16px).

## Elevation & Depth

Visual hierarchy avoids generic drop shadows, adopting precise structural separation inspired by scientific instrumentation and modern defense consoles.

- **Level 0 (Base Work surface)**: Flat `#F4F7FA` or live MapGL canvas.
- **Level 1 (Docked Surfaces & Cards)**: Solid `#FFFFFF`, bordered by 1px solid `#E2E8F0`. No shadow.
- **Level 2 (Floating GIS HUD Controls)**: Semi-opaque surfaces (`#FFFFFF` at 92% opacity with 8px backdrop blur) bordered by 1px `#CBD5E1`. Shadow: `0 4px 6px -1px rgba(15, 30, 46, 0.08), 0 2px 4px -2px rgba(15, 30, 46, 0.06)`.
- **Level 3 (Modal Alerts & Overlays)**: Surface `#FFFFFF`, bordered by 1px solid `#94A3B8`. Shadow: `0 20px 25px -5px rgba(15, 30, 46, 0.15), 0 8px 10px -6px rgba(15, 30, 46, 0.1)`.
- **Level 4 (Critical Emergency Broadcasts)**: Inset 2px `#EF4444` rim with a diffused ambient glow (`0 0 24px -4px rgba(239, 68, 68, 0.35)`).

## Shapes

The design system adopts a crisp, disciplined curvature model (Level 1: Soft, 4px base radius). This geometry preserves the professional density needed for GIS toolbars, compact multi-layer toggles, and data-dense matrices without appearing dated or razor-sharp.

- **Action Controls & Inputs**: 4px border radius.
- **Cards, Panels & Windows**: 6px (`rounded-lg` adaptation) border radius.
- **Floating HUD Chips & Coordinate Pills**: 4px radius; full circular/pill curves are forbidden except for live event status pips.

## Components

### Buttons
- **Primary Operational**: Solid `#11243A` background, `#FFFFFF` text, 4px radius, 32px standard height. Hover: `#1B3552`. Active: `#0F1E2E`. Focus: 2px ring of `#38BDF8`.
- **Analytical Action**: Solid `#0D9488` background, `#FFFFFF` text. Used exclusively for GIS spatial triggers (e.g., "Run InSAR Pipeline", "Buffer Zone"). Hover: `#0F766E`.
- **Emergency Action**: Solid `#EF4444` background, `#FFFFFF` text. Used for early warning siren dispatches.
- **Map Floating Tool Icons**: 32x32px square, `#FFFFFF` background, 1px `#E2E8F0` border, `#172B3A` iconography.

### Status Badges & Chips
- **Telemetry Indicators**: Rendered in uppercase using `label-telemetry-micro` font (`JetBrains Mono`). Height 18px, padding 2px 6px, radius 2px. Includes a 6px diameter indicator dot aligned left.
- **Risk Level Tags**: Solid background matching designated hazard tokens (`#10B981`, `#F59E0B`, `#F97316`, `#EF4444`), white bold text, zero ambient shadow.

### Input Fields & Spatial Selectors
- **Input Elements**: 32px height, `#FFFFFF` background, 1px `#CBD5E1` border, `14px` typography. Active focus: 1px `#0D9488` border with 2px `#0D9488` ring at 15% opacity.
- **Coordinate Inputs**: Rendered exclusively in `label-code` (`JetBrains Mono`), right-aligned numeric increments with explicit N/E coordinate quadrant labels.

### Data Tables & Sensor Feeds
- **Header**: `#F8FAFC` background, 1px `#E2E8F0` bottom border, uppercase 11px text with 0.05em tracking, `#64748B`.
- **Row**: 36px dense height, alternate zebra striping prohibited; demarcated by 1px `#F1F5F9` bottom borders. Selected row receives a left 3px `#0D9488` vertical bar and `#F0FDFA` background tint.

### Cards & Analytical Panels
- Structural cards use `#FFFFFF` fill with a subtle 1px `#E2E8F0` border. Headers are 36px high, featuring a discrete icon, uppercase section title, and optional badge or tool action right-aligned.

### GIS-Specific Components
- **Layer Toggle Stack**: Vertical group of checkbox items featuring layer visibility eye icon, color-ramp legend strip (2px height), layer opacity slider (4px track), and layer source status tag.
- **Hazard Warning Banner**: Top-anchored alert strip using a high-contrast `#EF4444` background, featuring an animated warning glyph, primary station location, alert timestamp, and immediate broadcast triggers.