---
version: 1
slug: "lab-src-main-tsx"
primary_target: "lab/src/main.tsx"
related_targets: ["lab/src/style.css","lab/index.html"]
---

# Retrieval bench

Scope: `lab/src/main.tsx`, `lab/src/style.css`, `lab/index.html`.
Mode: Operate. Existing React/Headless UI dashboard; code-led redesign.

The owner asked to replace the generic UI using Impeccable and confirmed that
comparing retrieval methods and inspecting evidence takes priority. Known
product truth is recorded in PRODUCT.md. Build directly using that confirmed
task; visual details are implementation choices within the authorized redesign.

## Direction contract

THESIS: A research comparison workspace that keeps the question, methods,
ranking differences, and original evidence together. Remove the large opening
hero and separated metric cards that pushed the passages down the page.

OWN-WORLD: Cool light work surfaces under a slate-blue shell, compact system
sans, precise tabular figures, blue/ochre/violet/teal method markers, and one
consistent control family. Colors identify methods, selection, and state.

STORY: Pick or edit a question, compare all four methods, inspect a passage
across rankings, then record an observation or review a label against its source.

FIRST VIEWPORT: Compact shell and tabs; a narrow question queue at left;
query toolbar at right with Compare all 4 as the primary action. Results use a
shared metrics table and four aligned passage columns on wide screens. A
passage opens a side inspector showing its rank in every method. Phones fold
the library behind Browse questions and stack the evidence methods.

FORM: Research-paper method comparison, grounded candidate 3; seed:779388b6533d5e56.
Other grounded forms considered: annotated source manuscript, specification
diff, survey coding sheet, reference catalog, experiment protocol, review rubric.
The catalog's dense notation reinforced aligned comparison; the consumer-app
form reinforced readable touch controls. Decorative or theatrical forms do not
improve this local evidence-inspection task.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Verification boundaries

Use actual API data for metrics, ranks, source identity, and status. Never invent
quality gains or human assessments. Existing local reviews are preserved.
Automated browser fixtures are test doubles, separate from live model checks.
No new fonts, network assets, raster art, or runtime dependencies are required.
