# Harvest: https://github.com/GoogleChrome/modern-web-guidance.git

Commit `583b65a74d801452949eee62242c1e432b804b1e` · specimen `2b79787396486a0f…` · compared against: `skills`

**Licence:** `LICENSE`, `package.json: license Apache-2.0`

## Rules for whoever fills this in

1. Work from the units below and cite them by id. Quote at most 25 words of specimen text per idea.
2. Masked units (see INVENTORY.md) are never copied, not even paraphrased into an instruction we run.
3. An idea needs a **check**: a test, detector or measured run that would show it helps here.
   An unrun check counts for nothing.
4. Standing is counted, not chosen: **robust** = 2+ independent sources, **fragile** = 1, **gone** = 0. My own reasoning is never a source.
5. Withdrawn ideas stay in the ledger with the reason.
6. Judge each unit before reading the key at the bottom. Some units were chosen at random as a control.

## Units to review

| # | Unit | Words | Closest of ours | Overlap | Idea? (y/n + one line) |
|---|---|---|---|---|---|
| 1 | `skills/modern-web-guidance/guides/ui-components/tooltip.md#positioning-the-tooltip` | 115 | `cloudflare/references/turnstile/configuration.md` | 0.132 || y (ref): anchor-positioned tooltip pattern |
| 2 | `skills/modern-web-guidance/guides/performance/performance.md#interaction-to-next-paint-inp-main-thread-unblocking` | 34 | `web-perf/SKILL.md` | 0.474 || n: INP unblocking, web-perf already covers it (0.47 overlap) |
| 3 | `skills/modern-web-guidance/guides/js/capture-location-agnostic-data.md#example-partial-dates-plainmonthday-and-plainyearmonth` | 112 | `component-factory/SKILL.md` | 0.146 || y (ref): Temporal PlainMonthDay/PlainYearMonth for partial dates |
| 4 | `skills/modern-web-guidance/guides/performance/performance.md#don-ts-4` | 107 | `cloudflare/references/turnstile/configuration.md` | 0.161 || y (ref): concrete perf don'ts list |
| 5 | `skills/modern-web-guidance/guides/ui-atoms/responsive-table.md#1-markup-and-layout` | 124 | `component-factory/SKILL.md` | 0.175 || y (ref): responsive-table markup |
| 6 | `skills/modern-web-guidance/guides/ui-components/persistent-app-tours.md#css` | 33 | `cloudflare/references/images/api.md` | 0.158 || n: 33-word CSS fragment |
| 7 | `skills/modern-web-guidance/guides/performance/out-of-order-html-streaming.md#api-reference-matrix` | 96 | `cloudflare/references/stream/patterns.md` | 0.147 || y (ref): out-of-order streaming API matrix |
| 8 | `skills/modern-web-guidance/guides/forms/forms.md#code-example-5` | 54 | `cloudflare/references/web-analytics/README.md` | 0.174 || n: code fragment, no idea |
| 9 | `skills/modern-web-guidance/guides/forms/autofill-highlight-inputs.md#customize-the-styling-of-autofilled-form-fields` | 92 | `cloudflare/references/turnstile/spin.md` | 0.356 || n: autofill styling trivia |
| 10 | `README.md#javascript-apis-95-features` | 5507 | `frontend-design/SKILL.md` | 0.121 || n: README feature index |
| 11 | `LICENSE` | 1581 | `core-sample/SKILL.md` | 0.161 || n: licence text |
| 12 | `skills/modern-web-guidance/guides/ui-components/persistent-toast-notifications.md#fallbacks-browser-support-for-arianotify` | 199 | `frontend-design/SKILL.md` | 0.286 || y (ref): ariaNotify with fallback |
| 13 | `skills/modern-web-guidance/guides/css/animate-to-intrinsic-sizes.md#example-calculated-intrinsic-inline-size` | 45 | `cloudflare/references/flagship/gotchas.md` | 0.15 || n: fragment |
| 14 | `skills/modern-web-guidance/guides/ui-components/hovercard.md#3-animating-entry-and-exit` | 269 | `frontend-design/SKILL.md` | 0.168 || y (ref): hovercard entry/exit animation |
| 15 | `README.md#html-dom-38-features` | 138 | `cloudflare/references/email-workers/guide.md` | 0.153 || n: README index |
| 16 | `skills/modern-web-guidance/guides/forms/animated-select-picker.md#animated-select-picker` | 83 | `frontend-design/SKILL.md` | 0.174 || n: heading-only stub |
| 17 | `skills/chrome-extensions/references/extensions/tab-management.md#events` | 50 | `cloudflare/references/turn/gotchas.md` | 0.176 || n: extension API trivia |
| 18 | `.github/img/logo-square.svg` | 568 | `one-yes-application/SKILL.md` | 0.049 || n: SVG artwork |
| 19 | `.github/img/shield-check.svg` | 31 | `cloudflare/references/analytics-engine/gotchas.md` | 0.176 || n: SVG artwork |
| 20 | `skills/modern-web-guidance/guides/ui-atoms/scroll-position-aware-elements.md#overview` | 54 | `core-sample/SKILL.md` | 0.308 || n: overview stub |
| 21 | `skills/modern-web-guidance/guides/visual-design/visual-effects.md#depth-and-texture` | 52 | `cloudflare/references/graphql-api/api.md` | 0.172 || n: generic |
| 22 | `skills/modern-web-guidance/guides/js/calculate-event-differentials.md#calculating-event-differentials-and-formatting-durations-wit` | 86 | `cloudflare/references/d1/patterns.md` | 0.173 || y (ref): Temporal durations |
| 23 | `skills/modern-web-guidance/guides/ui-components/navigation-drawer.md#4-detect-open-and-closed-state` | 264 | `core-sample/SKILL.md` | 0.245 || n: drawer state detail |
| 24 | `skills/modern-web-guidance/guides/ui-atoms/single-line-overflow.md#2-expand-the-element` | 69 | `component-factory/SKILL.md` | 0.172 || n: fragment |
| 25 | `.github/img/modern-web-guidance.svg` | 547 | `cloudflare/references/browser-rendering/api.md` | 0.033 || n: SVG artwork |
| 26 | `skills/modern-web-guidance/guides/ui-components/hovercard.md#2-positioning-with-anchor-positioning` | 66 | `cloudflare/references/cron-triggers/gotchas.md` | 0.111 || n: duplicate of #1 |
| 27 | `skills/modern-web-guidance/guides/built-in-ai/translator.md#supported-languages` | 144 | `cloudflare/references/ai-search/README.md` | 0.06 || n: language list |
| 28 | `README.md#css-layout-147-features` | 461 | `frontend-design/SKILL.md` | 0.094 || n: README index |
| 29 | `skills/modern-web-guidance/guides/ui-behaviors/2d-panning.md#best-practices-constraints` | 217 | `touchstone/SKILL.md` | 0.17 || y (ref): 2D panning constraints |
| 30 | `skills/modern-web-guidance/guides/ui-behaviors/2d-panning.md#option-2-javascript-fallback-wheel-pointermove-with-scrollle` | 361 | `frontend-design/SKILL.md` | 0.139 || n: JS fallback detail |

## Idea ledger

| Idea | From (unit ids) | Lands in (our file) | Adaptation | Sources | Standing | Check | Status |
|---|---|---|---|---|---|---|---|
| | | | | | | unrun | proposed |

## Control key (read after judging)

R = ranked by novelty against our skills, C = random control (seeded by specimen hash).

1:R 2:C 3:R 4:R 5:R 6:R 7:R 8:R 9:C 10:R 11:R 12:C 13:R 14:R 15:R 16:R 17:R 18:R 19:R 20:C 21:R 22:R 23:C 24:R 25:R 26:R 27:R 28:R 29:R 30:R

If the C rows give as many ideas as the R rows, the novelty ranking adds nothing and should be replaced, not trusted.
