# IS373 Course Reference (group content system)

IS373-001, Fall 2026 · Deliverable 3: group content system + problem research.

**Team:** Bridget McTiernan · Ann Carlos / GitHub: apink634 · Dhruvi Malusare / GitHub: dhruvi0805

A tool that turns the IS373 course material spread across Canvas, course sites and GitHub repos into a reviewed, searchable reference: a **command cheat sheet** (command, what it does, why you'd use it) and a **glossary** (term, plain-English meaning, related terms). AI drafts each entry from the course sources, a teammate reviews and approves it, and only approved entries are published, each linked to the page it came from.

This repository is our one shared record for Plan, Build, Checked Release and Improve. The plan lives in [docs/plan.md](docs/plan.md); the app lives in `app/`.

## Build status

| Issue | Slice | Owner | Status |
| --- | --- | --- | --- |
| [#4](https://github.com/mcbridgeee/is373-group-course-reference/issues/4) | App skeleton, tests, CI | Bridget | merged ([#10](https://github.com/mcbridgeee/is373-group-course-reference/pull/10)), checked in CI |
| [#5](https://github.com/mcbridgeee/is373-group-course-reference/issues/5) | Import S02–S05 (several files per source), skip unchanged re-imports | Ann | checked locally: all 5 sources, 68 sections; second import 0 added, 0 changed |
| [#6](https://github.com/mcbridgeee/is373-group-course-reference/issues/6) | AI drafting | Dhruvi | planned |
| [#7](https://github.com/mcbridgeee/is373-group-course-reference/issues/7) | Review queue | Bridget | checked locally and in CI |
| [#8](https://github.com/mcbridgeee/is373-group-course-reference/issues/8) | Reference page and search | Bridget | checked locally and in CI |
| [#9](https://github.com/mcbridgeee/is373-group-course-reference/issues/9) | Hosting on Bridget's server | Bridget | planned |
| [#14](https://github.com/mcbridgeee/is373-group-course-reference/issues/14) | Bridget's version of import and drafting | Bridget | merged, hosted |
| [#16](https://github.com/mcbridgeee/is373-group-course-reference/issues/16) | Site design and "How it works" page | Bridget | checked locally and in CI |

## Run it locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
python -m app.manage add-reviewer YOURNAME           # asks for a password
python -m app.manage import all                      # import (or re-import) S01 to S05
python -m app.manage embed                           # embed new or changed sections (sqlite-vec)
python -m app.manage retrieve "How do I create a Git branch?"   # closest sections
python -m app.manage import S01                      # run twice: second says "no changes"
python -m app.manage draft                           # needs GROQ_API_KEY in your environment
uvicorn app.main:create_app --factory --reload   # http://127.0.0.1:8000, reviewers sign in at /login
```

**How we work:** one issue, one branch, one pull request. Never push to `main`; merge after CI passes and a teammate reviews. The shared tables are in `app/db.py`; change them only in a PR everyone sees.

## Research review index

**Status labels:** `proposed` = not agreed by all members yet · `agreed` · `planned` = not run yet · `observed locally` · `observed hosted`.

| Item | Link | Status | Reviewed / checked |
| --- | --- | --- | --- |
| Reader, problem and research question | [Reader](docs/plan.md#reader-problem-and-research-question) | agreed | outside peer planned ([#3](https://github.com/mcbridgeee/is373-group-course-reference/issues/3)) |
| Permitted sources | [Sources](docs/plan.md#permitted-sources) | agreed | all five sources checked Nov 17 ([source check](docs/plan.md#source-check-run-on-nov-17-executed-not-planned)); instructor permission not yet confirmed |
| Observations vs. assumptions | [Evidence](docs/plan.md#observations-vs-assumptions) | agreed | assumption checks planned |
| Two approaches compared | [Approaches](docs/plan.md#two-approaches) | agreed | outside peer planned ([#3](https://github.com/mcbridgeee/is373-group-course-reference/issues/3)) |
| Vector, graph or both | [Retrieval](docs/plan.md#vector-graph-or-both) | agreed | keyword vs. vector comparison defined in [#2](https://github.com/mcbridgeee/is373-group-course-reference/issues/2) |
| Workflow and one source traced | [Workflow](docs/plan.md#workflow-and-one-source-traced) | agreed | source step verified Nov 17; later steps planned |
| Success criteria | [Criteria](docs/plan.md#success-criteria) | agreed | re-import criterion revised in [#1](https://github.com/mcbridgeee/is373-group-course-reference/issues/1) |
| Stories and checks | [Stories](docs/plan.md#stories-and-checks) | agreed | story 5 revised in [#1](https://github.com/mcbridgeee/is373-group-course-reference/issues/1); all checks planned |
| Evaluation set | [Evaluation](docs/plan.md#evaluation-set) | agreed | E1, E2, E5 revised in [#2](https://github.com/mcbridgeee/is373-group-course-reference/issues/2); E7 added for [#1](https://github.com/mcbridgeee/is373-group-course-reference/issues/1); all planned |
| Owners and reviewers | [Owners](docs/plan.md#owners-and-reviewers) | agreed | Ann accepted her slice in [#1](https://github.com/mcbridgeee/is373-group-course-reference/issues/1); Dhruvi accepted the AI drafting slice on Nov 17. |
| Each member's contribution | [Contributions](docs/contributions.md) | in progress | |

## Peer feedback log

| Date | Peer | What they tried | What they said / did | Our decision | Change link |
| --- | --- | --- | --- | --- | --- |
| Nov 16 | Ann (teammate) | Reviewed story 5 and her import slice | Asked how a re-import knows content is the same and what it reports | Store a hash per section; skip unchanged sections, report changed ones and send only those back to review | [#1](https://github.com/mcbridgeee/is373-group-course-reference/issues/1) · story 5, E7 |
| Nov 16 | Dhruvi (teammate) | Reviewed the evaluation set | Asked for a measurable pass rule and a defined no-match result | Compare keyword and vector rank with a top-three pass; E5 passes only with the no-match message and zero results | [#2](https://github.com/mcbridgeee/is373-group-course-reference/issues/2) · [9f30238](https://github.com/mcbridgeee/is373-group-course-reference/commit/9f30238de88284b7b16599323ece57084253b7e4) |
| planned, Nov 17/19 workshop | outside peer (another team) | Follow the S01 source trace | not yet run | | [#3](https://github.com/mcbridgeee/is373-group-course-reference/issues/3) |

## Review history

| Stage | Due (Eastern) | All submitted |
| --- | --- | --- |
| Plan | Nov 17, 1 p.m. | |
| Demo (Final Product) | Dec 8 or 10, in class | |
| Build | Dec 11, 11:59 p.m. | |
| Checked Release | Dec 11, 11:59 p.m. | |
| Improve | Dec 11, 11:59 p.m. | |
