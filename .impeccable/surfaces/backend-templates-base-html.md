---
version: 1
slug: "backend-templates-base-html"
primary_target: "backend/templates/base.html"
related_targets: ["backend/static/css/ui.css"]
---

# Surface: FNET app shell and every operating screen

Scope: whole Django app (base shell + all pages). Mode: Operate. Users: field bankers on low-end Android outdoors, cashier at desktop, managers on laptop/phone. Constraints: big text, high contrast, icons + colour + numbers carry meaning, Twi-length labels, GH¢ figures, offline PWA, installable.

## Direction contract

THESIS: FNET runs like a well-kept market: every route, team and line is a coloured bay you can find at a glance. Refuses the grey SaaS dashboard with one blue accent.

OWN-WORLD: Royal-blue tarp shell (#2639B5 → deep #0D1247 rail/header), cool-tinted ground #F3F5FB, white work cards with 14px radius. Six market bay colours as team/line/data series: Earth green, Fire tomato, Water blue, Air sky, Pink, Green lime-teal, plus plantain yellow for MoMo and accent #0090F6. One saturated action colour (royal blue) only on pressable things. Icons sit in colour-filled bay tiles. Reversals carry a red VOID stamp; nothing vanishes.

STORY: Staff see today's money and who is where in one look, act with one tap, and trust every figure because state (pending, approved, void, locked) is always printed.

FIRST VIEWPORT: Desktop: deep-blue side rail (logo, grouped nav), top bar with page title and live chip, then KPI strip (collected today vs GH¢85,000 target, cash in office vs cap, approvals waiting), then the signature bay board. Phone: compact blue header, KPI cards, bay board, persistent bottom bar (Home, Route/Teller, Collect/Cash-up, Me); primary action sits bottom-right within thumb reach.

FORM: Market bays, grounded candidate 6 of 7 (assigned by roll). seed:a65062e40e9d7fe0. Raises: action-only colour + thumb bottom bar (from warm consumer app); VOID stamp state (from ticket wallet); team colour coding as a strip legend (from catalog sleeve); hairline-precise tables (from centre-rail setting).

Signature move: the bay board, each officer a row of six Line bays filling with that line's colour toward target; the same bay chips mark customers' lines in the field app and teams everywhere.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
