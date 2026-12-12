# Ekattor Studio

Product photo in, ad or video out. The customer never writes a prompt.

**Status (9 Dec 2026):** the new backend is being built from zero. There is no running app yet.

## Where to look

| What | Where |
|---|---|
| The plan, with pictures | [docs/plan/Ekattor-Studio-Plan.pdf](docs/plan/Ekattor-Studio-Plan.pdf) |
| The design | [docs/superpowers/specs/2026-12-09-generation-api-design.md](docs/superpowers/specs/2026-12-09-generation-api-design.md) |
| The build plan | [docs/superpowers/plans/2026-12-09-generation-api.md](docs/superpowers/plans/2026-12-09-generation-api.md) |
| The task board | run `kanban-md tui` (cards are in `kanban/tasks/`) |
| The screens (Figma) | [Ekattor Studio in Figma](https://www.figma.com/design/48KBqKKolimZvuYkjLmeFC/Ekattor-Studio) |
| Colors, fonts, components | [docs/DESIGN.md](docs/DESIGN.md) |
| What the product is and who it is for | [docs/PRODUCT.md](docs/PRODUCT.md) |
| Every decision and why | [docs/decision-log.md](docs/decision-log.md) |

## The old version

The first version (fixed style templates, no director) was deleted so the new code can grow from zero.
It is still in git, in commit `9ae1f56`. To read an old file:

```bash
git show 9ae1f56:app/services/video_editor.py
```
