# DESIGN.md

Single source of the design values and of their usage rules for the Mothra front (R-20261213-17, design I15). `src/styles/tokens.json` and `src/styles/tokens.css` are generated from this file by `npm run generate-tokens`; edit this file only. This version transcribes the `tokens.json` of tasks 4.1 and 4.2 and carries the values of task 4.4: the blue brand band (`hero-bg` blue-strong, `hero-text` white, `hero-muted` blue-pale), the roles `mark-bars-on-hero` and `focus-on-hero` with their pairs, and the tints of design I1. Contrast ratios in the Rule cells are computed with the WCAG 2.2 formula (thresholds: 4.5 for text, 3 for interface).

## Raw

| Name | Value | Rule |
|---|---|---|
| ink | `#16231C` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| paper | `#F6F2E7` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| sage | `#8A9E92` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| blue | `#2F7DE1` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| amber | `#D98A1C` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| gold | `#F2B630` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| dot | `#FBE3A0` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |
| white | `#FFFFFF` | Brand colour of the logos and the silhouette; never used directly by a component, only through a role token. |

## Derived

| Name | Value | Rule |
|---|---|---|
| amber-strong | `#9A5B0B` | Darker or softer variant of a brand colour, derived to pass its contrast pair; used only through a role token. |
| blue-strong | `#1F5FB8` | Darker or softer variant of a brand colour, derived to pass its contrast pair; used only through a role token. |
| ink-muted | `#5D6F65` | Darker or softer variant of a brand colour, derived to pass its contrast pair; used only through a role token. |
| blue-pale | `#D6E4F7` | Pale blue derived for the secondary text of the blue brand band; used only through a role token. |
| blue-light | `#9CC3F5` | Light blue derived for the five bars of the mark on the blue brand band; used only through a role token. |

## Light

| Name | Value | Rule |
|---|---|---|
| bg | `white` | Role colour; used only for its role, never as a raw brand colour. Background of: text, text-muted, accent-text, info, focus, verdict-confirmed, verdict-refuted, state-error, state-partial-evidence, series-lead, series-cycle, state-insufficient, state-insufficient-border. |
| surface | `#FBFCFE` | Role colour; used only for its role, never as a raw brand colour. Background of: text, text-muted, accent-text, info, focus, verdict-confirmed, verdict-refuted, verdict-not-settled, state-error, state-masked-border, state-insufficient-border, state-in-progress, state-not-tested, state-partial-evidence, state-insufficient, series-lead, series-cycle, data-wait-strong, data-work-strong, card-line, data-work. |
| border | `#C9D1D9` | Role colour; used only for its role, never as a raw brand colour. |
| text | `ink` | Role colour; used only for its role, never as a raw brand colour. Contrast: 16.26:1 on bg (text, body text on the page); 15.84:1 on surface (text, text on cards and panels); 13.45:1 on verdict-not-settled-tint (text, label of the not settled verdict on its tint); 14.59:1 on surface-tint (text, text on a tinted surface); 11.47:1 on data-work-tint (text, label inside the work part of a bar, in ink on a lighter work tint). |
| text-muted | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.35:1 on bg (text, secondary text on the page); 5.21:1 on surface (text, secondary text on cards); 4.80:1 on surface-tint (text, secondary text on a tinted surface). |
| accent-bg | `blue-strong` | Role colour; used only for its role, never as a raw brand colour. Background of: on-accent. |
| accent-text | `blue-strong` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.20:1 on bg (text, underlined link on the page); 6.04:1 on surface (text, underlined link on cards); 5.56:1 on surface-tint (text, underlined link on a tinted surface). |
| info | `blue-strong` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.20:1 on bg (text, information text on the page); 6.04:1 on surface (text, information text on cards). |
| focus | `blue` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.98:1 on surface (interface, focus ring on cards); 4.08:1 on bg (interface, focus ring on the page); 3.65:1 on nav-current-bg (interface, focus ring on the current entry of the side column); 3.66:1 on surface-tint (interface, focus ring on a tinted surface). |
| brand-primary | `amber` | Role colour; used only for its role, never as a raw brand colour. |
| brand-secondary | `gold` | Role colour; used only for its role, never as a raw brand colour. |
| brand-lab | `blue` | Role colour; used only for its role, never as a raw brand colour. |
| verdict-confirmed | `#0E6E63` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.12:1 on bg (text, confirmed verdict on the page); 5.97:1 on surface (text, confirmed verdict on cards); 5.14:1 on verdict-confirmed-tint (text, confirmed verdict on its tint). |
| verdict-confirmed-tint | `#DDEFEA` | Role colour; used only for its role, never as a raw brand colour. Background of: verdict-confirmed. |
| verdict-refuted | `#3B2470` | Role colour; used only for its role, never as a raw brand colour. Contrast: 12.56:1 on bg (text, refuted verdict on the page); 12.23:1 on surface (text, refuted verdict on cards); 10.02:1 on verdict-refuted-tint (text, refuted verdict on its tint). |
| verdict-not-settled | `#909090` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.11:1 on surface (interface, border and outline of the not settled verdict on cards (mid grey, never text)). |
| verdict-not-settled-tint | `#E8EAE8` | Role colour; used only for its role, never as a raw brand colour. Background of: text. |
| state-error | `#C62A1E` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.60:1 on bg (text, error text on the page); 5.45:1 on surface (text, error text on cards). |
| state-masked | `#3E4A44` | Role colour; used only for its role, never as a raw brand colour. Contrast: 7.36:1 on state-masked-bg (text, masked cell text). |
| state-masked-bg | `#E4E6DF` | Role colour; used only for its role, never as a raw brand colour. Background of: state-masked, state-masked-border. |
| state-masked-border | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.21:1 on surface (interface, dashed border of the masked cell); 4.25:1 on state-masked-bg (interface, dashed border of the masked cell on its own background). |
| state-insufficient | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.21:1 on surface (text, label of the insufficient sample in the chart); 5.35:1 on bg (text, label of the insufficient sample badge on the page, no fill). |
| state-insufficient-border | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.21:1 on surface (interface, dotted outline of insufficient sample, no fill); 5.35:1 on bg (interface, dotted outline of the insufficient sample card and badge on the page, no fill). |
| state-loading | `text-muted` | Role colour; used only for its role, never as a raw brand colour. |
| state-in-progress | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.21:1 on surface (interface, double outline of the in progress state). |
| state-not-tested | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.21:1 on surface (interface, full outline and empty circle of the not tested state). |
| state-partial-evidence | `info` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.20:1 on bg (text, partial evidence, signals link on the page); 6.04:1 on surface (text, partial evidence, signals link on cards). |
| series-lead | `#B5800A` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.38:1 on surface (interface, lead time series of the chart on cards); 3.47:1 on bg (interface, lead time series of the chart on the page). |
| series-cycle | `#2C8CC4` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.62:1 on surface (interface, cycle time series of the chart on cards); 3.71:1 on bg (interface, cycle time series of the chart on the page). |
| verdict-refuted-tint | `#E9E3F4` | Role colour; used only for its role, never as a raw brand colour. Background of: verdict-refuted. |
| nav-bg | `white` | Role colour; used only for its role, never as a raw brand colour. Background of: nav-text, nav-text-muted, nav-heading, nav-line, nav-mark-confirmed, nav-mark-refuted, nav-mark-neutral, mark-bars. |
| nav-text | `ink` | Role colour; used only for its role, never as a raw brand colour. Contrast: 16.26:1 on nav-bg (text, entries and fields of the side column). |
| nav-text-muted | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.35:1 on nav-bg (text, secondary entries of the side column). |
| nav-heading | `ink-muted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.35:1 on nav-bg (text, small section titles of the side column). |
| nav-current-bg | `paper` | Role colour; used only for its role, never as a raw brand colour. Background of: nav-current-text, nav-mark-confirmed, nav-mark-refuted, nav-mark-neutral, nav-current-mark, focus. |
| nav-current-text | `ink` | Role colour; used only for its role, never as a raw brand colour. Contrast: 14.54:1 on nav-current-bg (text, current entry of the side column). |
| nav-line | `card-line` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.24:1 on nav-bg (interface, frame of the buttons of the side column). |
| nav-mark-confirmed | `verdict-confirmed` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.12:1 on nav-bg (interface, confirmed marker in the side column); 5.47:1 on nav-current-bg (interface, confirmed marker on the current entry). |
| nav-mark-refuted | `verdict-refuted` | Role colour; used only for its role, never as a raw brand colour. Contrast: 12.56:1 on nav-bg (interface, refuted marker in the side column); 11.23:1 on nav-current-bg (interface, refuted marker on the current entry). |
| nav-mark-neutral | `#0E1511` | Role colour; used only for its role, never as a raw brand colour. Near-black chosen so that its CIELAB L* stays at least 15 from the confirmed and refuted markers (colour is never the only cue, WCAG 1.4.1). Contrast: 18.51:1 on nav-bg (interface, outline of the other markers in the side column); 16.55:1 on nav-current-bg (interface, outline of the other markers on the current entry). |
| surface-tint | `#EEF3FA` | Role colour; used only for its role, never as a raw brand colour. Background of: text, text-muted, accent-text, focus. |
| line-subtle | `#E3E8EF` | Role colour; used only for its role, never as a raw brand colour. |
| on-accent | `white` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.20:1 on accent-bg (text, main action, white text on the strong blue). |
| pictogram-detail | `brand-lab` | Role colour; used only for its role, never as a raw brand colour. Colour of the detail stroke of a pictogram (the value of brand-lab). |
| nav-current-mark | `blue` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.65:1 on nav-current-bg (interface, bar that marks the current entry of the side column). |
| hatch | `white` | Role colour; used only for its role, never as a raw brand colour. |
| hero-bg | `blue-strong` | Role colour; used only for its role, never as a raw brand colour. Background of: hero-text, hero-muted, focus-on-hero, mark-bars-on-hero. |
| hero-text | `white` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.20:1 on hero-bg (text, title of the brand band). |
| hero-muted | `blue-pale` | Role colour; used only for its role, never as a raw brand colour. Contrast: 4.81:1 on hero-bg (text, secondary text of the brand band, pale blue on the blue band). |
| hero-action-bg | `paper` | Role colour; used only for its role, never as a raw brand colour. |
| hero-action-text | `ink` | Role colour; used only for its role, never as a raw brand colour. |
| mark-bars | `blue` | Role colour; used only for its role, never as a raw brand colour. Contrast: 4.08:1 on nav-bg (interface, five bars of the silhouette in the side column). |
| mark-bars-on-hero | `blue-light` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.41:1 on hero-bg (interface, five bars of the mark on the brand band). The logo blue `mark-bars` is never used on the band. |
| focus-on-hero | `white` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.20:1 on hero-bg (interface, focus ring inside the brand band). |
| load-under | `verdict-confirmed` | Role colour; used only for its role, never as a raw brand colour. |
| load-over-threshold | `amber-strong` | Role colour; used only for its role, never as a raw brand colour. |
| load-over-capacity | `state-error` | Role colour; used only for its role, never as a raw brand colour. |
| load-track | `line-subtle` | Role colour; used only for its role, never as a raw brand colour. |
| banner-bg | `#FBEFD2` | Role colour; used only for its role, never as a raw brand colour. Background of: banner-text, banner-line. |
| banner-text | `#6E3F05` | Role colour; used only for its role, never as a raw brand colour. Contrast: 7.73:1 on banner-bg (text, synthetic data banner). |
| banner-line | `amber-strong` | Role colour; used only for its role, never as a raw brand colour. Contrast: 4.74:1 on banner-bg (interface, bottom line of the synthetic data banner). |
| data-wait | `#F2C66B` | Role colour; used only for its role, never as a raw brand colour. Background of: data-wait-text. |
| data-work | `series-cycle` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.62:1 on surface (interface, work part of a bar and of the chart on cards). |
| data-wait-text | `#4A2A02` | Role colour; used only for its role, never as a raw brand colour. Contrast: 8.05:1 on data-wait (text, label inside the waiting part of a bar). |
| data-work-tint | `#BFDDF0` | Role colour; used only for its role, never as a raw brand colour. Background of: text. |
| data-wait-strong | `amber-strong` | Role colour; used only for its role, never as a raw brand colour. Contrast: 5.28:1 on surface (text, key figure of the waiting on cards). |
| data-work-strong | `#1B5E85` | Role colour; used only for its role, never as a raw brand colour. Contrast: 6.85:1 on surface (text, key figure of the work on cards). |
| card-line | `#7E9487` | Role colour; used only for its role, never as a raw brand colour. Contrast: 3.16:1 on surface (interface, outline of the cards of the conviction pages). |

## Scale

| Name | Value | Rule |
|---|---|---|
| space-1 | `0.25rem` | Spacing step; margins, gaps and padding only, never a font size. |
| space-2 | `0.5rem` | Spacing step; margins, gaps and padding only, never a font size. |
| space-3 | `1rem` | Spacing step; margins, gaps and padding only, never a font size. |
| space-4 | `1.5rem` | Spacing step; margins, gaps and padding only, never a font size. |
| space-5 | `2rem` | Spacing step; margins, gaps and padding only, never a font size. |
| space-6 | `3rem` | Spacing step; margins, gaps and padding only, never a font size. |
| space-7 | `4rem` | Spacing step; margins, gaps and padding only, never a font size. |
| section-gap | `4.5rem` | Spacing step; margins, gaps and padding only, never a font size. |
| target-min | `2.75rem` | Layout or motion value; never a colour. |
| radius-card | `0.75rem` | Corner radius; borders and boxes only. |
| motion-duration | `150ms` | Layout or motion value; never a colour. |
| nav-mark-width | `0.375rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| nav-width | `17rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| nav-width-collapsed | `4.5rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| content-max-width-wide | `88rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| icon-stroke | `1.75` | Dimension of a box, line or icon; never a colour or a spacing step. |
| font-family-display | `"Outfit", system-ui, sans-serif` | Font stack; text only. |
| font-size-display | `3.5rem` | Font size; text only, never a spacing. |
| font-size-display-fluid | `12vw` | Font size; text only, never a spacing. |
| hero-figure-size | `22rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| hero-figure-size-small | `10rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| font-family | `"IBM Plex Sans", system-ui, sans-serif` | Font stack; text only. |
| font-family-heading | `"IBM Plex Serif", Georgia, serif` | Font stack; text only. |
| font-weight-regular | `400` | Font weight; text only. |
| font-weight-strong | `600` | Font weight; text only. |
| font-weight-bold | `700` | Font weight; text only. |
| font-weight-display | `800` | Font weight; text only. |
| line-height-body | `1.7` | Line height; text only. |
| line-height-tight | `1.3` | Line height; text only. |
| line-height-heading | `1.2` | Line height; text only. |
| line-height-none | `1` | Line height; text only. |
| font-size-base | `1rem` | Font size; text only, never a spacing. |
| font-size-statement | `2.375rem` | Font size; text only, never a spacing. |
| font-size-figure | `4rem` | Font size; text only, never a spacing. |
| font-size-small | `0.875rem` | Font size; text only, never a spacing. |
| font-size-title | `1.5rem` | Font size; text only, never a spacing. |
| font-size-section | `1.25rem` | Font size; text only, never a spacing. |
| border-width | `1px` | Dimension of a box, line or icon; never a colour or a spacing step. |
| series-line-width | `2px` | Dimension of a box, line or icon; never a colour or a spacing step. |
| focus-ring-width | `4px` | Dimension of a box, line or icon; never a colour or a spacing step. |
| focus-ring-offset | `0.25rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| radius | `0.25rem` | Corner radius; borders and boxes only. |
| content-max-width | `60rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| shell-min-height | `100vh` | Dimension of a box, line or icon; never a colour or a spacing step. |
| logo-height | `2.5rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| icon-size | `1.5rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| barre-p85-hauteur | `1rem` | Layout or motion value; never a colour. |
| fiche-signal-border-width | `0.25rem` | Dimension of a box, line or icon; never a colour or a spacing step. |
| cell-masked-background | `{state-masked-bg}` | Display style of a masked or insufficient cell; cells only. |
| cell-masked-color | `{state-masked}` | Display style of a masked or insufficient cell; cells only. |
| cell-masked-border-color | `{state-masked-border}` | Display style of a masked or insufficient cell; cells only. |
| cell-masked-font-style | `italic` | Display style of a masked or insufficient cell; cells only. |
| cell-masked-border-style | `dashed` | Display style of a masked or insufficient cell; cells only. |
| cell-insufficient-border-color | `{state-insufficient-border}` | Display style of a masked or insufficient cell; cells only. |
| cell-insufficient-border-style | `dotted` | Display style of a masked or insufficient cell; cells only. |
| cell-insufficient-background | `transparent` | Display style of a masked or insufficient cell; cells only. |
| cell-insufficient-font-style | `normal` | Display style of a masked or insufficient cell; cells only. |

## Pairs

| Foreground | Background | Kind | Usage |
|---|---|---|---|
| text | bg | text | body text on the page |
| text | surface | text | text on cards and panels |
| text-muted | bg | text | secondary text on the page |
| text-muted | surface | text | secondary text on cards |
| accent-text | bg | text | underlined link on the page |
| accent-text | surface | text | underlined link on cards |
| on-accent | accent-bg | text | main action, white text on the strong blue |
| info | bg | text | information text on the page |
| info | surface | text | information text on cards |
| focus | surface | interface | focus ring on cards |
| focus | bg | interface | focus ring on the page |
| verdict-confirmed | bg | text | confirmed verdict on the page |
| verdict-confirmed | surface | text | confirmed verdict on cards |
| verdict-confirmed | verdict-confirmed-tint | text | confirmed verdict on its tint |
| verdict-refuted | bg | text | refuted verdict on the page |
| verdict-refuted | surface | text | refuted verdict on cards |
| verdict-not-settled | surface | interface | border and outline of the not settled verdict on cards (mid grey, never text) |
| text | verdict-not-settled-tint | text | label of the not settled verdict on its tint |
| state-error | bg | text | error text on the page |
| state-error | surface | text | error text on cards |
| state-masked | state-masked-bg | text | masked cell text |
| state-masked-border | surface | interface | dashed border of the masked cell |
| state-masked-border | state-masked-bg | interface | dashed border of the masked cell on its own background |
| state-insufficient-border | surface | interface | dotted outline of insufficient sample, no fill |
| state-in-progress | surface | interface | double outline of the in progress state |
| state-not-tested | surface | interface | full outline and empty circle of the not tested state |
| state-partial-evidence | bg | text | partial evidence, signals link on the page |
| state-partial-evidence | surface | text | partial evidence, signals link on cards |
| state-insufficient | surface | text | label of the insufficient sample in the chart |
| series-lead | surface | interface | lead time series of the chart on cards |
| series-lead | bg | interface | lead time series of the chart on the page |
| series-cycle | surface | interface | cycle time series of the chart on cards |
| series-cycle | bg | interface | cycle time series of the chart on the page |
| nav-text | nav-bg | text | entries and fields of the side column |
| nav-text-muted | nav-bg | text | secondary entries of the side column |
| nav-heading | nav-bg | text | small section titles of the side column |
| nav-current-text | nav-current-bg | text | current entry of the side column |
| nav-line | nav-bg | interface | frame of the buttons of the side column |
| nav-mark-confirmed | nav-bg | interface | confirmed marker in the side column |
| nav-mark-refuted | nav-bg | interface | refuted marker in the side column |
| nav-mark-neutral | nav-bg | interface | outline of the other markers in the side column |
| nav-mark-confirmed | nav-current-bg | interface | confirmed marker on the current entry |
| nav-mark-refuted | nav-current-bg | interface | refuted marker on the current entry |
| nav-mark-neutral | nav-current-bg | interface | outline of the other markers on the current entry |
| hero-text | hero-bg | text | title of the brand band |
| hero-muted | hero-bg | text | secondary text of the brand band (pale blue on the blue band) |
| text | surface-tint | text | text on a tinted surface |
| text-muted | surface-tint | text | secondary text on a tinted surface |
| accent-text | surface-tint | text | underlined link on a tinted surface |
| nav-current-mark | nav-current-bg | interface | bar that marks the current entry of the side column |
| focus-on-hero | hero-bg | interface | focus ring inside the brand band |
| focus | nav-current-bg | interface | focus ring on the current entry of the side column |
| focus | surface-tint | interface | focus ring on a tinted surface |
| mark-bars-on-hero | hero-bg | interface | five bars of the mark on the brand band |
| mark-bars | nav-bg | interface | five bars of the silhouette in the side column |
| banner-text | banner-bg | text | synthetic data banner |
| banner-line | banner-bg | interface | bottom line of the synthetic data banner |
| data-wait-text | data-wait | text | label inside the waiting part of a bar |
| text | data-work-tint | text | label inside the work part of a bar, in ink on a lighter work tint |
| data-wait-strong | surface | text | key figure of the waiting on cards |
| data-work-strong | surface | text | key figure of the work on cards |
| card-line | surface | interface | outline of the cards of the conviction pages |
| verdict-refuted | verdict-refuted-tint | text | refuted verdict on its tint |
| data-work | surface | interface | work part of a bar and of the chart on cards |
| state-insufficient | bg | text | label of the insufficient sample badge on the page, no fill |
| state-insufficient-border | bg | interface | dotted outline of the insufficient sample card and badge on the page, no fill |

## States

| State | Label | Icon | Outline |
|---|---|---|---|
| verdict-confirmed | verdict.confirmed | check | solid |
| verdict-refuted | verdict.refuted | cross | solid |
| verdict-not-settled | verdict.not_settled | tilde | solid |
| state-masked | cellState.masked | none | dashed |
| state-insufficient | state.insufficient_sample | ellipsis | dotted |
| state-error | state.error | alert | solid |
| state-loading | page.loading | indicator | none |
| state-in-progress | state.in_progress | clock | double |
| state-not-tested | state.not_tested | circle-empty | solid |
| state-partial-evidence | state.partial_evidence_signals | info | hatched |

## Components

Documentation for the agents; none of this section enters `tokens.json`. Behaviour is proved by the component and screen tests of the change.

### BandeauMarque

The brand band opens every screen of the shell with one `h1`. The family of the title follows one rule: `font-family-heading` (Plex Serif) for the statement of a conviction, `font-family-display` (Outfit) for the title of every other screen, the home and the sheets included. Colours come from `hero-bg`, `hero-text`, `hero-muted` and the focus ring of the band; no colour literal. The logo never appears in the band. The mark (silhouette or Mascot) is on the right of the title, centred vertically, on one row, as long as the longest word of the title fits beside it; when it no longer fits (320 px), the mark goes under the title. The title never breaks a word (no hyphenation, no break inside a word). So that a long word fits, the `font-family-display` title reads `font-size-display` on a wide screen and follows the width of a narrow one (`font-size-display-fluid`), never under `font-size-statement`. At 320 px (reflow, WCAG 1.4.10) nothing in the content overflows: cards use a column of at most 100 % of the width, long words wrap, data tables follow the rule of TableRegion, charts and fields never exceed their container. The band of the home is as high as the mark (`hero-figure-size`) plus the block padding; no other height is set.

### Silhouette

The five-bar silhouette of the brand. Decorative; its bars use `mark-bars` in the side column and `mark-bars-on-hero` on the band. Large (`hero-figure-size`) in the band of the home when no Mascot replaces it, small (`hero-figure-size-small`) in the band of every other screen.

### Mascotte

The Mascot is decorative: `aria-hidden="true"`, empty alternative text, no text node, no title, no `aria-label`, never focusable, never clickable, never alone and never carrying information. Its drawing is the neutral pose without change; the eye shape is painted in the colour of the body (`hero-text`), as in the neutral pose, so no notch shows under the chin; only the dot takes the colour of the band. It appears on the home band only, in place of the large silhouette. Size: `hero-figure-size`. No animation. It has no name in any screen text, catalogue key, prop or identifier; documentation says "the Mascot".

### MotifBarres

The bar motif drawn from the silhouette geometry; decorative, colours by role token only, never carrying information.

### Logo

The logo is in the side column only (`NavigationLaterale`), never in the band. The supplied file is copied byte for byte with its C2PA provenance block; accessible name `logo.pmzilla.alt`, link to the home. The file is delivered without background and no background is drawn behind it. The side column is separated from the content by a right border in `line-subtle`.

### Pictogramme

A line drawing on a 24 px grid taken from the source folder of the pictograms, of a closed list of names: `accueil`, `convictions`, `mesures`, `fiches`, `big-room`, `reglages`, `langue`, `compte`, `replier`, `deplier`. Decorative: `aria-hidden="true"`, no text, no title, never focusable, always beside a written label (a pictogram alone is refused by the static render test), a name outside the list is refused. The ink stroke is `currentColor`; the detail takes the role token whose value is `brand-lab`, set by a rule of the stylesheet (never in the paths). Size `icon-size`, stroke `icon-stroke`, round caps and joins. The paths carry no colour and no unit.

### BoutonRepli

The collapse button of the side column: a real `button`, `aria-controls` the column, `aria-expanded` true when the column is expanded, accessible name `nav.collapse` expanded and `nav.expand` collapsed. Its pictogram is `replier` expanded and `deplier` collapsed (two drawings, no rotation). Its label is visible expanded and visually hidden collapsed (never `display: none`). It keeps the same place in the column in both states; minimum height and width `target-min`; focus ring `focus-ring-*`. The collapsed state lives in the memory of the shell only: expanded at each load, kept between screens, never in browser storage. Collapsed, the column reads `nav-width-collapsed`, shows the silhouette and the pictograms, keeps the language and the account as two buttons at the bottom (pictograms `langue` and `compte`, names `language.label` and `account.me.title` as tooltips; a click expands the column and puts the focus on the field), so that collapsing removes no function, hides the section headings and the role note (one plain paragraph `nav-note`, small, `nav-text-muted`, at the place of the Big Room entry when the caller lacks its role: no link, button or pictogram), and the main column reads `content-max-width-wide`. Each label stays in the accessible tree and is shown as a tooltip beside its entry on hover and on keyboard focus (text on surface), closed by Escape without moving the focus; transitions read `motion-duration` and are none under `prefers-reduced-motion: reduce`.

### LienEvitement

The skip link: the first focusable element of every screen of the shell, text `nav.skipToContent`, target the main content (`id` given by the shell, `tabindex="-1"`). Out of sight until it takes the focus, then shown at the top left of the screen with the focus ring; minimum height `target-min`; text `nav-text` on `nav-bg`. Activating it moves the focus to the main content without changing the address of the screen.

### Button

One drawing for every button (`bouton`; `fiche-bouton` on a sheet adds its margin only): `on-accent` on `accent-bg`, minimum target `target-min`. It is kept for the main action of the screen or of its form. The quiet variant (`button-quiet`: `accent-text` on `surface`, outline in `accent-text`) is for every secondary action, for a deletion or a withdrawal, for an action repeated on each line of a list, and for a button that opens or closes a block (a `fiche-bouton` with `aria-expanded` takes it by itself). In the side column a button is drawn on the column with `nav-text` and `nav-line`. A new button takes one of these drawings; no screen draws its own.

### Dates

A date follows the language of the screen and has two forms, both written by `src/i18n/dates.ts`: `shortDate` in a table, on a line of a list or beside a label of the method face, `longDate` in a sentence. Nothing else: no date as the service sends it (`YYYY-MM-DD`), no format written in a screen. Declared limit: the date input is drawn by the browser and follows the browser's own language.

### ErreurAvecReessai

The error of a reading: the sentence of its code (`role="alert"`) and, when trying again can succeed, the button `page.retry` that asks the same reading once per click. Trying again can succeed when the server or the database did not answer and when the service failed. The button never follows the refusal of a right or of an input, nor the refusal of a write: the form keeps its own button. Every screen and every panel shows a failed reading through this component; the identity read by the side column keeps its own short alert (see MonCompte).

### Competing explanations

A sheet lists the explanations that weigh on its verdict, each with its state and its reason. The state of an explanation whose measure is not built yet reads `fiche.explanationState.not_computed` ("Pas encore calculée"); it stays on the sheet because it keeps the verdict from being confirmed. An explanation that is not computed and does not weigh on the verdict is absent from the sheet. "Non mesurable" is kept for an explanation that the data can never measure, with its reason. One function gives the key of the state on every sheet: `explanationStateKey`.

### Charts

Every chart has the three: its axes (the unit on the value axis, the quarter, the team or the release on the other), its values (a graduated scale, or the value written on the mark), and, when there is nothing to draw, the sentence `tableau.chart.empty` at the place of the drawing. An empty frame is never shown. The bars of a sheet follow the same rule: a bar without a value holds its reason inside the band (masked, no data, insufficient sample), and the bar of a quarter carries its days. A figure stays masked in a chart as it is in its table; the sentence never says why there is nothing.

### TableRegion

The frame of every data table. In a cell, lines break between words only, never inside a word. A table that does not fit scrolls sideways in its frame; the page itself never scrolls sideways. The frame is reached by the keyboard (`tabindex="0"`, the arrow keys scroll it), has `role="region"` and a name from the catalogue, and shows the focus ring. No screen writes its own frame.

### Checkbox

A checkbox keeps its normal size (`space-3`) with its label beside it, in one `label` of class `checkbox-label`. The minimum target `target-min` applies to the clickable zone, which is the box and its label together, never to the box alone. One choice per line.

### MonCompte

The "My account" block of the side column (`MonCompte`, French "Mon compte"): a `section` with the heading `account.me.title` in the style of the column headings (`nav-heading`), the field of the caller's identifier, then the labels of the roles read for it (`account.me.roles`), or `accounts.noRole` when it holds none; never a role code. A refusal of the reading is shown as an alert, translated by its catalogue key, only once an identifier has been typed. The note `account.me.declared` closes the block. Spacing reads `space-2` and `space-3`; no colour of its own.
