# Design Spec — SmartCanteen

## 1. Visual Tone
Friendly, fresh, appetising, uncluttered. Warm accent (food) balanced with calm neutrals; generous whitespace; rounded surfaces. Student UI is **mobile-first** and playful-lite; admin UI is **dense, data-first, desktop-first**.

## 2. Design Tokens (`static/css/tokens.css`)

```css
:root {
  /* Brand */
  --brand-500: #F97316;   /* orange – primary action */
  --brand-600: #EA580C;   /* hover */
  --brand-100: #FFEDD5;   /* tint */
  --accent-500: #0F766E;  /* teal – secondary / admin accents */

  /* Neutrals */
  --bg: #FAFAF9;
  --surface: #FFFFFF;
  --border: #E7E5E4;
  --text: #1C1917;
  --text-muted: #57534E;

  /* Semantic */
  --success: #16A34A;  --success-bg: #DCFCE7;
  --warning: #D97706;  --warning-bg: #FEF3C7;
  --danger:  #DC2626;  --danger-bg:  #FEE2E2;
  --info:    #2563EB;  --info-bg:    #DBEAFE;

  /* Spacing (4px base) */
  --s-1: 4px; --s-2: 8px; --s-3: 12px; --s-4: 16px;
  --s-5: 24px; --s-6: 32px; --s-7: 48px;

  /* Radius & elevation */
  --r-sm: 6px; --r-md: 10px; --r-lg: 16px; --r-pill: 999px;
  --shadow-1: 0 1px 2px rgba(0,0,0,.06);
  --shadow-2: 0 4px 12px rgba(0,0,0,.08);

  /* Type */
  --font-sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, monospace;
}
```

**Contrast:** Text `#1C1917` on `#FAFAF9` ≈ 16:1. White text on `--brand-600` ≈ 4.6:1 (AA for normal text). Do **not** use white on `--brand-500` for small text; use `--brand-600` for filled buttons.

## 3. Typography

| Role | Size / Line | Weight | Usage |
|---|---|---|---|
| Display | 32 / 40 | 700 | Landing hero, pickup code context |
| H1 | 24 / 32 | 700 | Page titles |
| H2 | 20 / 28 | 600 | Section titles |
| H3 | 16 / 24 | 600 | Card titles |
| Body | 16 / 24 | 400 | Default |
| Small | 14 / 20 | 400 | Meta, helper text |
| Caption | 12 / 16 | 500 | Badges, chart labels |
| Pickup code | 40 / 48 mono | 700, letter-spacing .15em | Confirmation screen |

Load Inter via Google Fonts (400, 500, 600, 700) with `font-display: swap`.

## 4. Layout Rules

- **Breakpoints:** `sm` 480, `md` 768, `lg` 1024, `xl` 1280.
- **Student:** single column ≤ 767px; menu grid becomes 2 cols at `md`, 3 at `lg`. Max content width 1100px.
- **Admin:** fixed left sidebar (240px) ≥ `lg`; collapses to top hamburger below. Content max 1280px. KPI cards in 4-col grid → 2 → 1.
- **Spacing:** use the 4px scale only; section gaps `--s-6`, card padding `--s-4` (mobile) / `--s-5` (desktop).
- **Touch targets:** ≥ 44×44px on student UI.
- **Sticky elements:** student bottom action bar (cart total + CTA) on mobile; admin top bar with date and user menu.

## 5. Components

### Buttons
| Variant | Style |
|---|---|
| Primary | bg `--brand-600`, text white, radius `--r-md`, height 44, hover darker 8% |
| Secondary | white bg, 1px `--border`, text `--text` |
| Ghost | transparent, text `--brand-600` |
| Danger | bg `--danger`, text white |
| Disabled | 50% opacity, `cursor:not-allowed`, no hover |
States: default, hover, focus-visible (2px `--info` outline, 2px offset), active (scale .98), loading (spinner, label retained).

### Meal Card
Image/emoji 16:10 top, name (H3), category chip, price, veg dot (green/red square), **Popular** pill (brand tint with 🔥), stock hint ("Only 6 left" in warning), qty stepper (− 1 +). Radius `--r-lg`, `--shadow-1`, hover `--shadow-2`.

### Slot Card
Time range (H3), remaining spots, **crowd bar** (8px height pill, filled by ratio, colour by level) + text label ("Low", "Busy"), optional **Recommended** chip (success-bg, success text, ✓ icon). Selected state: 2px `--brand-600` border + check icon. Full: greyed with "Full".

### Badges / Chips
Pill radius, 12px caption text, tint backgrounds. Status mapping: confirmed → info, collected → success, cancelled → neutral, no_show → danger.

### Forms
Label above field, 44px inputs, 1px `--border`, focus 2px `--brand-500` ring. Inline error text in `--danger` with icon below field; `aria-describedby` linked. Helper text `--text-muted`.

### Tables (admin)
Zebra off; 1px row separators; sticky header; 48px rows; row hover `#F5F5F4`; right-aligned numerics; empty state row with illustration + CTA.

### Cards / KPI tiles
White surface, `--r-lg`, 1px border, KPI value 28/36 bold, delta chip (▲ green / ▼ red).

### Modals & Toasts
Modal: 480px max, overlay `rgba(0,0,0,.45)`, focus trap, Esc closes. Toast: bottom-centre mobile / top-right desktop, auto-dismiss 4s, errors persist until closed.

### Skeletons
Neutral `#E7E5E4` shimmer blocks matching component dimensions.

## 6. Charts (Chart.js)
- Palette in order: `#F97316`, `#0F766E`, `#2563EB`, `#A855F7`, `#EAB308`.
- Predicted vs actual: **actual** solid line, **predicted** dashed line, same hue.
- Slot heatmap: sequential orange scale (`#FFEDD5` → `#C2410C`), values labelled.
- Always include axis titles, tooltips, and a text/table alternative below the chart for screen readers.
- Gridlines `--border`; no 3D, no gradients; max 5 series.

## 7. Iconography
Lucide icon set (outline, 1.75 stroke). Sizes 16 / 20 / 24. Always paired with a text label for primary actions.

## 8. Motion
- Duration 150–200ms, `ease-out`; page transitions none.
- Add-to-cart: quick scale pulse on count badge.
- Respect `prefers-reduced-motion: reduce` (disable non-essential animation).

## 9. Voice and Microcopy
- Short, friendly, active voice: "Reserve my meal", "Pick a time", "You're all set!"
- Errors say what happened + what to do: "That slot just filled up. Pick another time."
- Avoid jargon ("model", "regression") on the student side; use "Popular today" and "Quieter time".

## 10. Accessibility Checklist
- [ ] Contrast AA for all text and UI boundaries
- [ ] Visible focus on every interactive element
- [ ] Form fields have labels; errors announced
- [ ] Crowd/status never colour-only
- [ ] Semantic landmarks (`header`, `nav`, `main`)
- [ ] Alt text / `aria-label` on icons-only buttons
- [ ] Zoom to 200% without loss of function

## 11. Wireframe Notes (low-fi)

**Student – Menu (mobile)**
```
┌──────────────────────────┐
│ SmartCanteen    [👤]     │
│ [Today] [Tomorrow]       │
│ ┌──────────┐┌──────────┐ │
│ │ Meal img ││ Meal img │ │
│ │ Name  🔥 ││ Name     │ │
│ │ ₹60  −1+ ││ ₹40  −1+ │ │
│ └──────────┘└──────────┘ │
│ ...                      │
├──────────────────────────┤
│ 2 items · ₹100 [Choose ⏱]│
└──────────────────────────┘
```

**Admin – Dashboard (desktop)**
```
┌────────┬─────────────────────────────────────┐
│ Logo   │ Date ▾                    Admin ▾   │
│ Home   ├─────────────────────────────────────┤
│ Meals  │ [Res today][Peak slot][MAE][Waste%] │
│ Menu   │ ┌ Predicted vs actual ─┐┌ Slot load ┐│
│ Slots  │ │       line chart     ││  heatmap  ││
│ Res.   │ └──────────────────────┘└───────────┘│
│ Model  │ ┌ Top meals tomorrow ─────────────┐  │
└────────┴─────────────────────────────────────┘
```
