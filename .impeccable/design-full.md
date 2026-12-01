---
name: RAG Lab
description: A local research workspace for comparing retrieval methods and inspecting evidence.
colors:
  accent: "#3451b2"
  accent-hover: "#263e8e"
  selection: "#e9edfb"
  dense: "#3562ad"
  dense-ground: "#edf2fb"
  keyword: "#946307"
  keyword-ground: "#faf4e5"
  hybrid: "#7752b8"
  hybrid-ground: "#f3edfc"
  reranked: "#08776f"
  reranked-ground: "#eaf5f3"
  danger: "#a02b35"
  warning: "#805b16"
  success: "#24654c"
  ink: "#252c3d"
  muted: "#60697b"
  shell: "#242f4b"
  ground: "#f5f6fa"
  surface: "#ffffff"
  line: "#dce0eb"
  field-line: "#bfc6d6"
  focus: "#6b83da"
  chip-ground: "#edf0f6"
  chip-ink: "#535e77"
typography:
  headline:
    fontFamily: '"Segoe UI", "Helvetica Neue", system-ui, sans-serif'
    fontSize: "1.85rem"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "-0.025em"
  title:
    fontFamily: '"Segoe UI", "Helvetica Neue", system-ui, sans-serif'
    fontSize: "1.2rem"
    fontWeight: 650
    lineHeight: 1.4
  subheading:
    fontFamily: '"Segoe UI", "Helvetica Neue", system-ui, sans-serif'
    fontSize: "1rem"
    fontWeight: 650
    lineHeight: 1.5
  body:
    fontFamily: '"Segoe UI", "Helvetica Neue", system-ui, sans-serif'
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: '"Segoe UI", "Helvetica Neue", system-ui, sans-serif'
    fontSize: "0.875rem"
    fontWeight: 600
    lineHeight: 1.5
  passage:
    fontFamily: '"Segoe UI", "Helvetica Neue", system-ui, sans-serif'
    fontSize: "1.1rem"
    fontWeight: 400
    lineHeight: 1.8
rounded:
  control: "6px"
  panel: "12px"
  inset: "8px"
  badge: "4px"
spacing:
  space-1: "4px"
  space-2: "8px"
  space-3: "12px"
  space-4: "16px"
  space-5: "24px"
  space-6: "32px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
    padding: "9px 13px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "#3c4864"
    rounded: "{rounded.control}"
    padding: "9px 13px"
  button-text:
    backgroundColor: "transparent"
    textColor: "{colors.accent}"
    padding: "8px 2px"
  field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "9px 11px"
  navigation-tab:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    padding: "12px 0 13px"
  chip:
    backgroundColor: "{colors.chip-ground}"
    textColor: "{colors.chip-ink}"
    rounded: "{rounded.badge}"
    padding: "3px 7px"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.panel}"
    padding: "22px"
  radio:
    rounded: "{rounded.control}"
    padding: "10px 12px"
  evidence-row:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    padding: "14px 0"
  comparison-table:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.inset}"
---

# Design System: RAG Lab

## Overview

**Creative North Star: "The Retrieval Bench"**

The Retrieval Bench is a compact, precise research workspace. Cool light surfaces, a slate shell, and restrained controls give the source text and ranking differences room to carry the interface. The implemented world favors readable evidence and aligned measurements over promotional display typography.

Method identities persist through the legend, results, metrics, and inspector. Color supports names and explicit states; actual run data supplies the content. Saved confirmations float at the lower edge without shifting the work, allow manual dismissal, and clear after six seconds. Application fonts come from the host platform, and authored SVG supplies the icons and favicon without runtime network assets. This record was extracted from `lab/src/main.tsx`, `lab/src/style.css`, and `lab/index.html` on 2026-11-22; the surface composition belongs in `.impeccable/surfaces/lab-src-main-tsx.md`.

**Key Characteristics:**

- Cool light work surfaces beneath a slate shell.
- Compact application typography and tabular measurements.
- Four persistent, text-labeled method identities.
- Flat bordered panels with a single elevated inspector.
- Keyboard-visible states and a folded question library on phones.

## Colors

The palette combines a cool neutral foundation with a blue action accent and distinct method markers. Frontmatter values are the normative primitives.

### Primary

- **Research Blue** (`accent`, `accent-hover`): primary actions, active tabs, inspection links, and text carets. Pale **Selection Blue** (`selection`) identifies the selected question and radio choice.

### Secondary

- **Dense Blue** (`dense`, `dense-ground`): the Dense method's marker, ranks, and traced passage background.
- **Keyword Ochre** (`keyword`, `keyword-ground`): the Keyword method's marker, ranks, and traced passage background.
- **Hybrid Violet** (`hybrid`, `hybrid-ground`): the Hybrid method's marker, ranks, and traced passage background.
- **Reranker Teal** (`reranked`, `reranked-ground`): the Hybrid + reranker method's marker, ranks, and traced passage background.
- **Problem Red**, **Caution Ochre**, and **Saved Green** (`danger`, `warning`, `success`): error, warning, and saved-state text paired with tinted backgrounds and explicit messages. Method ochre and warning ochre remain distinct roles.

### Neutral

- **Slate Shell** (`shell`): the compact application header and browser theme color.
- **Cool Ground** (`ground`) and **White Surface** (`surface`): application canvas and working panels.
- **Graphite Ink** (`ink`) and **Muted Slate** (`muted`): primary reading and supporting metadata.
- **Panel Line** (`line`) and **Field Line** (`field-line`): container separation and control boundaries.
- **Cool Badge** (`chip-ground`, `chip-ink`): quiet context and count labels.
- **Focus Blue** (`focus`): the visible keyboard outline.

**The Method Identity Rule.** Keep each method's named color consistent across legend, metric row, passage rank, and inspector trace; always show its text label.

## Typography

**Body and application heading font:** Segoe UI, Helvetica Neue, system-ui, sans-serif. The host selects the first available family; no font files are fetched. There is no separate display-face role.

The type is compact and direct. Weight distinguishes headings and actions; tabular numerals align metrics, ranks, counts, and configuration summaries. Code and diagnostics use the browser's monospace face for code content only.

### Hierarchy

- **Headline:** the page heading uses the `headline` role; on phones its size becomes (1.65rem).
- **Title:** section headings use the `title` role.
- **Subheading:** ordinary tertiary headings use `subheading`; compact method headings use (0.9rem).
- **Body:** `body` runs on a root size of (14px). Supporting copy commonly uses (0.875rem) or (0.95rem), and metadata uses (0.8rem); readable text stays at or above (12px).
- **Label:** `label` identifies fields; primary and secondary buttons use (0.9rem, 600).
- **Passage:** inspector text uses `passage`, preserves source whitespace, and caps reading measure at (68ch). Result previews use (0.9rem, line-height 1.6) and clamp to four lines. Expected-answer text uses (1.15rem, line-height 1.6).

**The Measured Figures Rule.** Use tabular numerals wherever the interface compares metrics, rank positions, counts, or budgets.

## Layout

The application centers within a maximum width of (1920px), with desktop side gutters of (28px). The shell is (58px) high. The working grid pairs a (248px) question library with a flexible content column and a (28px) gap; the library is sticky (20px) from the top. Assessment mode uses the full content width, with two columns in a maximum width of (1320px).

Results share one horizontally scrollable metric table and a four-column evidence grid. Passage rows remain text-led; common chunk identities receive a method-tinted background together on hover or keyboard focus. Source prose generally caps at (75ch); the run question caps at (75ch), and empty-state explanation at (58ch).

The spacing scale runs from `space-1` through `space-6`; it describes the declared rhythm rather than replacing observed component padding. Panels use the component values in frontmatter, while the query composer has compact padding (18px 20px 0).

- At widths at or below (1250px), gutters and grid gaps become (20px), the library becomes (220px), evidence becomes two columns, settings become three columns, and the inline budget summary hides.
- At or below (900px), the library becomes (200px), evidence stacks, query actions stack, and method headers become horizontal.
- At or below (680px), gutters become (16px), the shell becomes (56px), and the workspace becomes one column. The question library folds behind Browse questions; opening it reveals search, split selection, and a bounded scrolling list. Tabs retain text and hide icons. The action buttons share width with a minimum height of (44px); general fields use (16px) text, and settings use two columns. The more specific query textarea retains its (1rem) type. Assessments stack, inspector traces use two columns, and provenance becomes one column.

## Elevation & Depth

Working panels are flat: white surfaces and full thin borders create separation without card shadows. Muted inset surfaces group provenance, trace data, source corpus, and diagnostics. The inspector alone receives a directional soft shadow over a dimmed backdrop; it stays attached to the right edge and fills the viewport height.

### Shadow Vocabulary

- **Inspector separation** (`box-shadow: -12px 0 48px #15234729`): separates the evidence drawer from the workspace. The backdrop is (`#101b3659`).

**The Working Surface Rule.** Use borders and tonal separation for resting workspace panels; reserve the existing soft shadow for the overlaid evidence inspector.

## Shapes

Controls have small, deliberate corners (`control`), and major panels use the broader `panel` radius. Inset tables, traces, provenance, and diagnostic blocks use `inset`; small context badges use `badge`. Question choices also use the inset radius. Status dots are circular; method markers are small squares (7px) with slightly softened corners (2px). Icons are authored stroke SVG with a common (24px) view box and (1.7) stroke width, usually rendered at (18px).

## Components

### Buttons

Primary and secondary actions are compact and steady. Both use the control radius, a thin full border, and a minimum height of (40px); the mobile minimum is described in Layout. The primary action uses Research Blue with white text and darkens on hover and press. The secondary action uses a white surface, slate text, and a field-colored border, with cool tinted hover and pressed fills. Text actions have transparent backgrounds and underline on hover.

Background and border changes use (160ms ease-out). Disabled buttons fade to (0.48) opacity and use a not-allowed cursor. Focus uses the shared outline (3px, offset 3px). Reduced-motion preferences remove transitions.

### Chips

Badges provide quiet context: count, split, retrieval-only state, relevance grade, and assessment verdict. They use the badge radius and `chip` colors. They are descriptive labels, without hover or selection behavior. The review count uses a closely related compact count badge with tabular numerals.

### Cards / Containers

Cards use the `card` token with a thin Panel Line border and no shadow. Query composition uses a compact padding variant, and on phones ordinary cards reduce padding to (18px). Evidence methods share a single panel separated by vertical or horizontal dividers according to the responsive grid, rather than floating as unrelated cards.

### Inputs / Fields

Fields use the `field` token, a thin Field Line border, and a darker hover border. The caret uses Research Blue. Focus uses the shared visible outline. Textareas resize vertically; the query textarea has a subtle near-white fill and a compact minimum height (64px), increasing to (96px) on phones. Search pairs an authored SVG with left text padding. Labels remain programmatic when visually hidden. Request processing disables the relevant fieldset; errors appear in a separately labeled alert banner.

### Navigation

Headless UI tabs switch among Playground, Label review, and Assessments. Tabs sit on one bottom rule; selection uses blue text, stronger weight, and a (2px) underline. Hover uses the action accent, and keyboard focus uses the global outline. The mobile treatment retains text and the review count while hiding decorative tab icons.

### Question choices and review decisions

Question buttons are full-width, left-aligned rows with compact metadata and up to three lines of question text. A pale blue fill and full border identify the active question. On narrow screens, selecting a question also closes the question browser. Review decisions use Headless UI radio choices with the same control radius, a blue selected fill and border, and explicit text states; disabled radio choices fade to (0.5) opacity.

### Evidence comparison and inspector

The shared table right-aligns three-decimal ranking metrics and integer milliseconds, while method labels align left. Missing or inapplicable metrics use an explicit unavailable placeholder; failures carry a Failed label. The table scrolls within its own keyboard-focusable region.

Passage rows show rank, source page, a relevance label (labeled-relevant passages add a check mark and Saved Green text), a four-line preview, and a trailing chevron; each row's accessible name is a short rank/page/relevance summary. Hover or focus traces the same chunk across visible methods. Selecting a passage opens the Headless UI dialog as a right-side inspector (up to 740px wide) with full source text; each method's rank, its own score (cosine, BM25, RRF with channel ranks, or cross-encoder with the change from its hybrid rank) or failure/absence state; the method it was opened from, outlined in that method's color and named in text; provenance; and raw diagnostics in a closed disclosure. The source text preserves whitespace; long identifiers wrap. Dialog focus and dismissal use Headless UI behavior, with an explicit Close action.

### Disclosures and feedback

Disclosures hide retrieval budgets, run timing/settings, and the full source corpus until requested. Their chevron rotates (90 degrees) when open. Error and warning banners stay in the normal content flow. Saved confirmations float at the lower right (full width on phones), bordered without a shadow, use `role="status"`, retain a manual dismiss action, and clear automatically after (6000ms); a failed answer generation shows no saved confirmation. Loading text names the running action with an elapsed time, the pressed button shows its own busy label, and retained results fade to (0.6) opacity while busy. The last four-method comparison stays below a later single-method run or answer. Empty states explain the next useful action.

## Do's and Don'ts

### Do:

- **Do** keep method names beside their consistent color markers.
- **Do** use tabular numerals and aligned columns for comparative values.
- **Do** keep source text readable and long provenance identifiers wrappable.
- **Do** preserve visible focus, programmatic labels, reduced-motion behavior, and narrow-screen question access.
- **Do** use local font fallbacks and authored SVG without runtime network assets.

### Don't:

- **Don't** replace evidence content with decorative charts or invented metrics.
- **Don't** use method color alone to communicate identity, error, or selection.
- **Don't** add shadows to resting workspace cards.
- **Don't** present unavailable metrics, unlabeled passages, or unreviewed labels as confirmed quality.
