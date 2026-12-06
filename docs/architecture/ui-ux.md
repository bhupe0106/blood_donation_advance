# UI/UX specification

## 1. Design intent

A calm, trustworthy, clinical-adjacent interface that still feels human. Red is
reserved for primary action and urgency, navy anchors structure, and generous
whitespace keeps dense operational screens readable.

## 2. Palette

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| Primary | `#DC2626` | `#EF4444`-ish | CTAs, active nav, urgent accents |
| Deep red | `#991B1B` / `#B91C1C` | — | Gradients, hover, emphasis |
| Navy / foreground | `#0F172A` | `#F8FAFC` text | Text, headings |
| Background | `#F8FAFC` | `#0B1220`-ish | Page background |
| Success | `#16A34A` | — | Verified, fulfilled, available |
| Destructive | red | red | Errors, destructive actions |

The palette is implemented as HSL CSS variables in
`apps/web/src/app/globals.css` and consumed by Tailwind (`bg-primary`,
`text-muted-foreground`, etc.). A `.dark` class toggles the theme; the choice is
persisted client-side.

## 3. Typography and shape

- System/Geist-style sans stack, tight tracking on headings.
- `--radius: 0.85rem` for a soft, modern card feel.
- Eyebrow labels (`text-xs uppercase tracking-[0.2em]`) for section context.
- Numeric and status text uses tabular alignment where relevant.

## 4. Layout

- **App shell** (`components/layout/app-shell.tsx`): fixed sidebar on desktop,
  slide-over on mobile, top bar with brand, search/quick actions, theme toggle,
  notification bell with unread count, and user menu.
- **Sections** group navigation: Overview, Requests, Donate, Facilities,
  Coordination, Insight, Administration — each item is role-filtered.
- **Auth layout** is centered and distraction-free.
- **Landing page** is public and marketing-oriented with live deployment stats
  clearly sourced from the database.
- Content max-width and responsive grid keep forms and tables readable.

## 5. Role-aware navigation

| Area | Visible to |
| --- | --- |
| Dashboard | All authenticated |
| Requests | Patient, volunteer, staff, admin |
| Donor profile / directory | Donor; directory for staff |
| Facilities | All (public), staff tools for staff |
| Appointments / Camps | Donor, volunteer, staff |
| Messages / Notifications | All authenticated |
| Inventory | Blood bank staff, admin |
| Analytics | Role-specific dashboards |
| Admin console | Regional / super admin |
| Support / Settings | All authenticated |

Hiding a nav item is cosmetic; the backend enforces access.

## 6. Components

- Hand-built shadcn-style primitives: `Button`, `Card`, `Badge`, `Input`,
  `Select`, `Textarea`, `Table`, `Dialog`, `Dropdown`, `Tabs`, `Skeleton`,
  `Alert`, `PageHeader`, `EmptyState`, `StatusBadge`.
- `Feedback` components standardize loading, empty, error and success states.
- `FacilityMap` loads Leaflet dynamically and uses `divIcon` markers.
- Recharts render analytics with accessible labels and legends.
- `StatusBadge` maps every domain status to a consistent colour and label.

## 7. Interaction patterns

- Forms validate client-side with Zod/RHF and surface server field errors.
- Destructive actions require confirmation and explain consequences.
- Long-running mutations show pending states and disable repeat submission.
- Toasts/inline alerts report success and failure; errors include the server
  `code` message.
- Pagination and filters preserve state in the URL where practical.
- Realtime updates (messages, notifications, request events) arrive over
  WebSockets with graceful polling fallback.

## 8. Accessibility

- Semantic landmarks, labelled inputs, `aria-*` on icon-only controls.
- Visible `:focus-visible` ring (primary colour, 2px offset).
- Colour is never the only signal; status uses text plus colour.
- Keyboard support for dialogs, dropdowns and navigation.
- `prefers-reduced-motion` respected for non-essential animation.
- Target WCAG 2.1 AA contrast; a formal audit is still required.

## 9. Dark mode

- Full token parity between light and dark.
- Maps, charts and badges are theme-aware.
- Theme is chosen by the user and stored locally; system preference is the
  default.

## 10. Responsive behaviour

- Mobile-first: single column, stacked cards, slide-over nav.
- Tables collapse to card lists or horizontal scroll with sticky headers.
- Touch targets ≥ 44px.
- The layout is usable from 360px upward.

## 11. PWA

- `manifest.webmanifest` with name, icons, theme colour and display mode.
- `sw.js` provides a cached shell and an `/offline` route.
- The app remains usable for reading cached shell content offline; it does not
  pretend to submit data offline.

## 12. Empty, loading and error states

- Every data view has a skeleton, an empty state with a next step, and an error
  state with retry.
- Missing capability (for example no facilities with coordinates) is explained,
  never hidden behind a dead button.
- Synthetic analytics and forecasts carry a visible warning label.

## 13. Copy and tone

- Direct, calm, non-alarming.
- Never imply guaranteed availability or clinical certainty.
- Emergency copy always directs to local emergency services.
- Tamil and English are supported in the assistant; broader localisation is
  future work.
