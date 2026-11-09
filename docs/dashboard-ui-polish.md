# Master Dashboard — UI/UX Polish Phase

**Scope:** visual / UX only. No business logic or API-contract changes
(`GET /api/v1/dashboard/overview` shape untouched). Direction: dark enterprise
(Linear / Vercel / Ahrefs), restrained teal accent, hierarchy over decoration.

## 1. Design tokens (new)
`frontend/src/app/globals.css` → scoped `.ds { … }` block + helper classes
(`.ds-card`, `.ds-card-i`, `.ds-hover`, `.ds-focus`, `.ds-skel`, `.tnum`).
`frontend/src/components/dashboard/tokens.ts` → JS mirror for recharts/SVG.

| Group | Tokens |
|---|---|
| Surfaces | `--ds-bg` (canvas), `--ds-s1` card, `--ds-s2` raised, `--ds-s3` hover |
| Borders | `--ds-bd`, `--ds-bd-strong`, `--ds-bd-accent` (alpha-blended) |
| Text | `--ds-t1…t4` (primary → faint) |
| Accent | `--ds-accent` teal `#2dd4bf`, `--ds-accent-bg` |
| Status | `--ds-ok/warn/bad` (muted) + `*-bg` |
| Chart | `--ds-c-top3` `#5eead4` → `--ds-c-top10` → `--ds-c-top100` (muted) |
| Radii | `--ds-r-sm 6` / `--ds-r 8` / `--ds-r-lg 10` (no bubble radii) |
| Elevation | `--ds-elev-1/2` (soft, tone-matched) |

Numbers use `.tnum` (tabular figures) everywhere.

## 2. Components polished
| Component | Before → After |
|---|---|
| `DashboardHeader` | static row → **sticky** context bar + last-synced freshness cue |
| `PropertySwitcher` | basic dropdown → enterprise site selector (status dots, domain meta, elevation) |
| `TimeRangeSwitcher` | pills → segmented control + compare toggle with icon |
| `OverviewKpiCard` | identical cards, icon-in-circle → flat tone icon, **primary/compact** variants, emphasis rail, tabular value, arrow-delta |
| `OverviewKpiRow` | 5 equal cards → **primary band** (AIO emphasised, rank, index) + **compact band** (backlinks, traffic) |
| `KeywordTrendChart` | flat lines → **line weight by priority**, faint Top-3 area, subtle grid, polished custom tooltip |
| `Panel` (shared) | icon circle + heavy CTA → flat tone icon, emphasis rail, freshness slot, **1 primary + ghost** CTAs |
| `AioImpactPanel` | red-everywhere → emphasis rail, danger tone only on numbers/severity chips |
| `IndexHealthPanel` | 3-color bar → segmented indexed/not/error bar + rate in header |
| `TrafficContextPanel` | cards → compact metric grid + freshness |
| `BacklinkSignals / Drops / Alerts` | restyled to tokens, muted status |
| `QuickActionsPanel` | 6 colored buttons → 1 primary + ghost tool buttons |
| `OverviewStates` | tailwind greys → token surfaces |
| `DataAvailabilityGate` | pulse box → shimmer skeleton (`.ds-skel`) |

## 3. Layout hierarchy (`dashboard/page.tsx`)
- Tier 1 sticky header → Tier 2 KPI bands → Tier 3 **full-width dominant chart**
  → Tier 4/5 **main + right-rail** split (`xl:grid-cols-12`, 8/4): strategic
  primary (AIO, Index) left; supporting modules + quick actions in the rail.
- Collapses gracefully: if no left blocks, supporting modules flow into a normal
  responsive grid. Desktop-first, usable down to laptop/mobile (stacks).
- Root wrapped in `.ds` so tokens apply; canvas uses `--ds-bg`.

## 4. Microcopy
Clear labels (“AI Overview ảnh hưởng”, “Tỷ lệ index”, “Từ khóa tụt hạng”), action
CTAs (“Gửi URL index”, “Chạy SEO Audit”, “Mở GSC Command”), priority tag “ƯU TIÊN #1”
on the AIO block.

## 5. Follow-ups (logic, out of this phase)
- **Compare overlay on the chart**: the overview API returns no previous-period
  series, so the chart has no dashed comparison line yet. Needs a backend
  `trends.keyword_distribution_prev` to render it.
- **Per-site status dots in the switcher**: only the *active* workspace has a
  derived health status (from the overview); other rows show a neutral dot until
  a lightweight multi-site health endpoint exists.
- **Freshness timestamps**: only GSC `as_of` is surfaced; other modules don’t yet
  return a `last_synced` to show per-block.

## Affected pages
Only the Master Dashboard (`/dashboard`). The shared `WorkspaceSwitcher` used by
other module tabs is a separate component and was not changed by this phase.
