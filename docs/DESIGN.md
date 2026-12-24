---
version: alpha
name: Lucky Predictions
description: A dark, dense one-page dashboard with a gold accent and colour-coded numbers.
colors:
  primary: "#f7c948"
  secondary: "#ff9f1c"
  surface: "#0b0f1a"
  surface-alt: "#0e1524"
  on-surface: "#eef2fb"
  muted: "#93a0bd"
  faint: "#5f6b85"
  error: "#ff5d6c"
  cold: "#4da6ff"
  success: "#37e0a6"
  violet: "#9b6dff"
typography:
  body:
    fontFamily: Inter
    fontSize: 13.5px
    fontWeight: 400
    lineHeight: 1.5
  heading:
    fontFamily: Space Grotesk
    fontSize: 30px
    fontWeight: 700
    lineHeight: 1.25
rounded:
  sm: 8px
  md: 14px
  lg: 18px
spacing:
  sm: 8px
  md: 16px
  lg: 24px
components:
  tab-active:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
  card:
    backgroundColor: "{colors.surface-alt}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.lg}"
    padding: "{spacing.md}"
---

# Design system: Lucky Predictions

Format: Google's DESIGN.md (`google-labs-code/design.md`, spec `alpha`). The values are the ones in the CSS of `src/dashboard.py`; lines marked "(inferred, please check)" are not.

## Overview

A playful but sober data page: dark ground, one gold accent, and a standing reminder that draws are random (inferred, please check).

## Colors

`primary` (gold) marks the brand, the active tab and the bonus ball. `error` is hot numbers and losses, `cold` is cold numbers and links, `success` is a correct position and a passed check, `violet` marks model cards. `muted` is secondary text and `faint` is captions. Colour is paired with a label or number (inferred, please check).

## Typography

`heading` (Space Grotesk) for titles, figures and ball numbers; `body` (Inter) for everything else.

## Layout

Content at most 1080px wide, a 12-column card grid with 16px gaps; below 820px cards go full width.

## Elevation & Depth

Translucent cards with a 1px border and backdrop blur; a soft shadow on the hero, balls and active tab.

## Shapes

`lg` on cards, `md` on tabs, `sm` on inputs and heatmap cells; balls are circles.

## Components

Tabs switch the game. Cards hold one analysis each, with an uppercase title and a coloured dot. KPI tiles show one figure with a small label. Balls show a ticket or result; the bonus ball is gold.

## Do's and Don'ts

- Do keep the disclaimer visible at the top.
- Do explain a statistic in plain words under its card.
- Don't present a predictor's ranking as an edge.

## Platforms

| Platform | Ships | Unit | Notes |
|---|---|---|---|
| web | yes | px | breakpoint 820px; current browsers (inferred, please check) |
| desktop | no | | |
| mobile | no | | the web page is used on phones (inferred, please check) |
| game | no | | |

## States

Default, hover and active for tabs; error text for the number checker; "no data yet" and "awaiting first results" for empty. Focus uses the browser default (inferred, please check). Loading does not apply: the data is embedded.

## Inputs

Mouse, touch and keyboard (inferred, please check). Tabs are buttons and the checker uses number inputs.

## Motion

Panel fade 350ms, ball pop 400ms, tab hover 180ms. No reduced-motion handling today.
