# Figure Intelligence repository audit

Authoritative baseline: 0.10.0-dev.4; clean synchronized git worktree. New candidate: 0.10.0-dev.5.

Read root README, package metadata, CHANGELOG, current root upgrade report (no package-local UPGRADE_IMPLEMENTATION_REPORT), PLOT_EDITOR, KNOWN_LIMITATIONS, ACCEPTANCE_REPORT, plots/plot-parameters/shiny-service/tools/contracts/auto-workflow/workflow/unified-workbench, native renderers, plot/workflow schemas and current workbench tests.

Already implemented: PlotManager, 20 R/Python adapters, fixed JSON inputs, analysis-recipe/results/revisions, parameter schemas and STYLE/VIEW/ANALYSIS/EXPORT, authenticated session Shiny HTTP/WS, VersionPolicy/dispatch fingerprint, AutoWorkflow/AutoReview, Store/artifacts/export/CLI numerical replay. Reuse all.

Extensions: register figure provenance on plots/runs/revisions/exports; Shiny comparison/context/validation/repair; Science cards; workflow composition; prompt and dynamic skill discovery. New: closed reference/recipe/data/validation schemas, upstream FigureManager, semantic interpretation/mapping, data readiness, bounded connector resolution, calibrated digitization, validation-linked repair records.

Compatibility risks: client-owned scientific evidence cannot certify PASS; image inspection must stay NOT_RUN absent trusted multimodal execution; approximate inputs must never be relabelled measured; recipe/revision lineage and session must be pinned; updates must respect expectedSequence, scientific Apply and version gates; immutable historical artifacts/test outputs must not be overwritten. Multi-panel geometry and imported methods outside adapter scope remain explicit deferred states. No paid model or arbitrary-source-code execution.
