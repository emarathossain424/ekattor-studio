---
name: Ekattor Studio
description: Calm white workspace with one bright navy for every action. Her photos and posts bring the color.
colors:
  brand: "#2340A8"
  brand-hover: "#1C3490"
  brand-soft: "#E8EDFA"
  on-brand: "#FFFFFF"
  page: "#FAFAFB"
  surface: "#FFFFFF"
  sunken: "#F7F8FA"
  line: "#E8EAEE"
  line-strong: "#D2D6DD"
  text: "#191B20"
  text-2: "#545862"
  text-3: "#676B75"
  success: "#136C37"
  success-soft: "#E8F5EC"
  warning: "#7A5200"
  warning-icon: "#D99A00"
  warning-soft: "#FFF4D4"
  danger: "#B42323"
  danger-soft: "#FCEBEA"
  info: "#2340A8"
  info-soft: "#E8EDFA"
typography:
  display:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "32px"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 650
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  heading:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.01em"
  subheading:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.45
  body:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.55
  body-bangla:
    fontFamily: "Noto Sans Bengali, Plus Jakarta Sans, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.7
  label:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.4
  small:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.5
  caption:
    fontFamily: "Plus Jakarta Sans, Noto Sans Bengali, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.4
rounded:
  xs: "6px"
  control: "8px"
  thumb: "10px"
  card: "14px"
  pill: "999px"
spacing:
  "1": "4px"
  "2": "8px"
  "3": "12px"
  "4": "16px"
  "5": "20px"
  "6": "24px"
  "8": "32px"
  "10": "40px"
  "14": "56px"
shadows:
  card: "0 1px 0 rgba(20,22,28,.04), 0 1px 3px rgba(20,22,28,.07)"
  popover: "0 4px 12px -2px rgba(20,22,28,.10), 0 12px 32px -8px rgba(20,22,28,.14)"
  button: "inset 0 1px 0 rgba(255,255,255,.16), 0 1px 1px rgba(0,0,0,.12), 0 2px 4px -1px rgba(0,0,0,.14)"
  focus: "0 0 0 3px #E8EDFA"
components:
  button-primary:
    backgroundColor: "{colors.brand}"
    textColor: "{colors.on-brand}"
    rounded: "{rounded.control}"
    height: "40px"
    padding: "0 18px"
    shadow: "{shadows.button}"
  button-primary-hover:
    backgroundColor: "{colors.brand-hover}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    border: "1px solid {colors.line-strong}"
    rounded: "{rounded.control}"
    height: "40px"
    padding: "0 16px"
  button-secondary-hover:
    backgroundColor: "{colors.sunken}"
  button-disabled:
    backgroundColor: "{colors.line}"
    textColor: "{colors.text-3}"
  chip:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    border: "1px solid {colors.line-strong}"
    rounded: "{rounded.pill}"
    height: "34px"
    padding: "0 14px"
  chip-selected:
    backgroundColor: "{colors.brand}"
    textColor: "{colors.on-brand}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    border: "1px solid {colors.line-strong}"
    rounded: "{rounded.control}"
    height: "40px"
    padding: "0 12px"
  input-focus:
    border: "1px solid {colors.brand}"
    shadow: "{shadows.focus}"
  card:
    backgroundColor: "{colors.surface}"
    border: "1px solid {colors.line}"
    rounded: "{rounded.card}"
    shadow: "{shadows.card}"
  sidebar:
    backgroundColor: "{colors.surface}"
    border: "1px solid {colors.line}"
    width: "232px"
  nav-item-current:
    backgroundColor: "{colors.brand-soft}"
    textColor: "{colors.text}"
    iconColor: "{colors.brand}"
    rounded: "{rounded.control}"
  step-current:
    backgroundColor: "{colors.brand-soft}"
    numberBackground: "{colors.brand}"
    rounded: "{rounded.pill}"
  drop-zone:
    backgroundColor: "{colors.sunken}"
    border: "1.5px dashed {colors.line-strong}"
    rounded: "{rounded.thumb}"
  skeleton:
    backgroundColor: "{colors.sunken}"
    rounded: "{rounded.xs}"
---

# Design System: Ekattor Studio

Figma (variables, text styles, components and all screens): https://www.figma.com/design/48KBqKKolimZvuYkjLmeFC/Ekattor-Studio

## Overview

Ekattor Studio is a work tool. A Bangladeshi Facebook seller opens it, makes a post or a video, and leaves. The screens stay calm, white and familiar so that **her product and her posts are the most colorful thing on the screen**. One color, bright navy, marks everything she can act on.

The feel we aim for is Shopify admin and Zeely: premium, clean and easy. Premium comes from details, not decoration: thin soft borders, light layered shadows, a slight raised look on the main button, steady spacing, and readable Bangla.

Light theme only for now. Sellers work in bright rooms and outdoors on phones, during the day.

Decisions behind this file live in decision-log.md (D57, D58). The old "Alpana" version of this file is kept as DESIGN-alpana-old.md.

## Colors

### Brand
- **Bright navy `#2340A8`** is the only brand color. Used for: the main button, selected chips, the current step, the current sidebar item's icon, links, focus rings, progress bars.
- **Brand soft `#E8EDFA`** is the light tint behind the current step and current sidebar item.
- Never used for decoration, big backgrounds or headings.

### Neutrals
- Page `#FAFAFB`, cards and sidebar pure white `#FFFFFF`, sunken areas (drop zone, skeletons, tabs track) `#F7F8FA`.
- Borders: `#E8EAEE` for cards and dividers, `#D2D6DD` for inputs and chips.
- Text: `#191B20` main, `#545862` second, `#676B75` hints and placeholders. All pass 4.5:1 on white.

### Status
- Success `#136C37` on `#E8F5EC`. Warning text `#7A5200` with an amber icon `#D99A00` on `#FFF4D4`. Error `#B42323` on `#FCEBEA`. Info uses the brand navy.
- Every status message carries an icon as well as a color, so color is never the only signal.

### Named Rules
- **One color for actions.** If something is navy, she can tap it.
- **Pictures bring the warmth.** Product photos and Bangladeshi example images give the app its life, not the UI color.
- **Gradients only in illustrations** (empty screens, maybe the upgrade card). Never on buttons, text or backgrounds.
- **No green as a brand color** (Helpxon uses green). Green appears only as the success status.

## Typography

- **English: Plus Jakarta Sans.** Friendly, rounded, premium.
- **Bangla: Noto Sans Bengali.** Clean joined letters (jukto borno) at every size.
- The font stack lists Jakarta first; the browser draws Bangla letters from Noto automatically.

### Hierarchy
| Token | Size / line | Weight | Use |
|---|---|---|---|
| display | 32 / 1.25 | 700 | Home greeting only |
| title | 24 / 1.3 | 650 | Page title ("Make an image") |
| heading | 18 / 1.4 | 600 | Section and panel titles |
| subheading | 15 / 1.45 | 600 | Card titles, layer names |
| body | 14 / 1.55 | 400 | Most text |
| body-bangla | 15 / 1.7 | 400 | Long Bangla text such as captions |
| label | 14 / 1.4 | 500 | Field labels, chips, buttons |
| small | 13 / 1.5 | 400 | Helper text, tips |
| caption | 12 / 1.4 | 500 | Thumbnail labels, counts |

### Named Rules
- **Bangla gets more room.** Long Bangla text uses body-bangla (bigger and taller lines), because joined letters need vertical space.
- **No all-caps labels and no small labels above headings.** The heading speaks for itself.
- **Numbers use tabular figures** (credits, prices) so they don't jump when they change.

## Layout

- App shell: white sidebar 232px on the left, page content on the right.
- Tool screens: a work column (form, questions, result) on the left, a 300px side panel on the right (tips, "From step 1", text layers).
- Spacing uses a 4px step: 4, 8, 12, 16, 20, 24, 32, 40, 56. Small gaps inside a group (8 to 12), big gaps between groups (24 to 32).
- The plan box sits at the bottom of the sidebar, with open space between the menu and it (D53).
- Mobile: the sidebar becomes a bottom bar, and the side panel moves under the work column.

## Elevation & Depth

### Shadow Vocabulary
- **card:** a hairline plus a soft 3px blur. For cards and panels.
- **popover:** a larger soft shadow. For dropdowns, menus and tooltips only.
- **button:** a thin top highlight plus a small drop. Only the primary button, so it looks slightly raised.

### Named Rules
- No colored glows, no hard offset shadows, no glass blur.
- Depth comes mostly from borders; shadows stay light.

## Shapes

- Corners: 6px for tiny things (skeleton bars, tags), 8px for buttons and inputs, 10px for thumbnails and the drop zone, 14px for cards, fully round for chips, avatars and step numbers.
- Icons: one outline set (Lucide style), 1.75 stroke, 18px. No emoji as icons.

## Components

### Buttons
- **Primary:** navy, white text, raised shadow. One per screen area. If the action costs **extra** credits (outside the total), the cost sits inside the button after a thin divider: "Change | 2 more credits". Next, See preview and Generate show no number; the total shows once on the upload screen (D69).
- **Secondary:** white with a gray border. For Back, See plans, Download.
- **Disabled:** gray fill, hint text, no shadow.
- Free actions show no "Free" label (D57).

### Chips
- Round, white with a gray border. Selected: navy fill, white text. Used for Occasion, Post on, question answers, caption language.

### Inputs
- 40px high, gray border, 8px corners. On focus: navy border plus a soft navy ring. Optional fields say "(optional)" in hint color next to the label.

### Steps
- "1 Upload, 2 Choices, 3 Result" in the page header. The current step has a soft navy pill and a navy number.

### Sidebar
- White, with a thin border on the right. The current item gets a soft navy background and a navy icon. Plan box pinned at the bottom.

### Drop zone
- Light gray, dashed border. On hover or drag: soft navy background, navy border.

### Loading
- No spinner screens. Gray skeleton rows appear where the content will be, then the real content fills the same place (D55).

### Text layers panel
- One row per text on the post, with a show/hide toggle. One row open at a time: words, font, size slider, shop colors (D56).

## Do's and Don'ts

### Do:
- Keep pages white and quiet; let her photo be the hero.
- Show the total cost once, on the upload screen. Show a cost on a button only when it adds extra credits (D69).
- Write in simple words; Bangla and English both look right.
- Give every state a design: hover, focus, disabled, loading, empty, error.

### Don't:
- Don't use gradients on buttons, text or backgrounds.
- Don't use purple-blue "AI" styling, glows or sparkle icons.
- Don't add a second brand color.
- Don't write "Free" or "No credits" anywhere.
- Don't use popups for normal tasks; open things in place.
