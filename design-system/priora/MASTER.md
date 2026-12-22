# PRIORA — Executive Dashboard

Applied skill: `.agents/skills/ui-ux-pro-max/SKILL.md`.
Verified style search: `executive-dashboard` (parent: data-dense-dashboard).
The generic government design-system search suggested an unsuitable single-column landing page; use the verified executive dashboard structure instead.

- Desktop: 246px white navigation, indigo gradient workspace header, pale gray canvas.
- Argon Dashboard Tailwind is the visual reference: rounded white cards, soft shadows, selected navigation on pale indigo, and restrained indigo actions. Keep PRIORA's data hierarchy and Indonesian public-sector content.
- Four KPI cards only. No fabricated trends or budgets; display real database totals.
- District bars with explicit counts; three-category donut with text legend.
- Inter, self-hosted through @fontsource; 29px page headings, compact desktop data typography. Mobile inputs retain comfortable sizing.
- Semantic CSS tokens in `FrontEnd/src/style.css`; 12px panel radius, subtle borders, minimal shadows.
- Sidebar collapses below 760px; KPI grid becomes two columns; detail form stacks.
- Native controls, visible labels and focus rings, skip link, reduced-motion support.
- Color never communicates category/status alone. Unassessed scores remain null.
- Authentication and API loading/error/empty states are explicit; no synthetic fallback dataset.
- Review forms preserve source data and require an audit reason. Concurrent updates reject stale versions.
