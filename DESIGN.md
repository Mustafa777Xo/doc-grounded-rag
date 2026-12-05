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

<!-- impeccable:design-map -->
Name: RAG Lab
Colors: primary: accent #3451b2; secondary: dense #3562ad; neutral: ink #252c3d; primary: accent-hover #263e8e; primary: selection #e9edfb; secondary: dense-ground #edf2fb; secondary: keyword #946307 (+17 more in the sidecar)
Fonts: Segoe UI (headline, title, subheading, body, label, passage)
Spacing: space-1 4px, space-2 8px, space-3 12px, space-4 16px, space-5 24px, space-6 32px
Radius: control 6px, panel 12px, inset 8px, badge 4px
North Star: "The Retrieval Bench"
Rules:
- The Method Identity Rule. Keep each method's named color consistent across legend, metric row, passage rank, and inspector trace; always show its text label.
- The Measured Figures Rule. Use tabular numerals wherever the interface compares metrics, rank positions, counts, or budgets.
- The Working Surface Rule. Use borders and tonal separation for resting workspace panels; reserve the existing soft shadow for the overlaid evidence inspector.
Elevation:
- Inspector separation: -12px 0 48px #15234729
Don't:
- Don't replace evidence content with decorative charts or invented metrics.
- Don't use method color alone to communicate identity, error, or selection.
- Don't add shadows to resting workspace cards.
- Don't present unavailable metrics, unlabeled passages, or unreviewed labels as confirmed quality.
Do:
- Do keep method names beside their consistent color markers.
- Do use tabular numerals and aligned columns for comparative values.
- Do keep source text readable and long provenance identifiers wrappable.
- Do preserve visible focus, programmatic labels, reduced-motion behavior, and narrow-screen question access.
- Do use local font fallbacks and authored SVG without runtime network assets.
Map: lab/src/main.tsx
Map: lab/src/style.css
Map: lab/index.html
Map: .impeccable/surfaces/lab-src-main-tsx.md
Full: .impeccable/design-full.md (read a section when you need its detail)
