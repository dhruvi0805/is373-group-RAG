# IS373 Course Reference (group content system)

IS373-001, Fall 2026 · Deliverable 3: group content system + problem research.

**Team:** Ann Carlos (apink634) · Bridget McTiernan (mcbridgeee) · Dhruvi Malusare (dhruvi0805)

A tool that turns the IS373 course material spread across Canvas, course sites and GitHub repos into a reviewed, searchable reference: a **command cheat sheet** (command, what it does, why you'd use it) and a **glossary** (term, plain-English meaning, related terms). AI drafts each entry from the course sources, a teammate reviews and approves it, and only approved entries are published, each linked to the page it came from.

This repository is our one shared record for Plan, Build, Checked Release and Improve. The plan lives in [docs/plan.md](docs/plan.md); the app lives in `app/`.

## Who does what

Dhruvi wrote the Dec 7 plan that split the work three ways, set the minimum for the final and wrote the five evaluation questions below. Earlier, Ann's review ([#1](https://github.com/mcbridgeee/is373-group-course-reference/issues/1)) shaped how re-imports work (story 5, E7), and Dhruvi's review ([#2](https://github.com/mcbridgeee/is373-group-course-reference/issues/2)) made the search checks measurable (E1, E2, E5). Each area has one owner and a teammate who reviews it.

| Area | Owner | Issues | Status |
| --- | --- | --- | --- |
| Sources: import S01 to S05 from GitHub, split into sections, skip unchanged re-imports, embed every section in SQLite (sqlite-vec) | Ann | [#5](https://github.com/mcbridgeee/is373-group-course-reference/issues/5), [#24](https://github.com/mcbridgeee/is373-group-course-reference/pull/24) | merged, hosted: 5 sources, 68 sections |
| Task plan, then the student experience: chat design, history, suggested questions, loading and error states, citations, phone layout, accessibility, the five evaluation questions | Dhruvi | [#29](https://github.com/mcbridgeee/is373-group-course-reference/issues/29) | in progress |
| Backend: retrieval, grounded answers with Groq, hosting and deploys | Bridget | [#22](https://github.com/mcbridgeee/is373-group-course-reference/issues/22), [#27](https://github.com/mcbridgeee/is373-group-course-reference/issues/27), [#9](https://github.com/mcbridgeee/is373-group-course-reference/issues/9) | merged, hosted |
| AI drafting of reference entries | Dhruvi | [#6](https://github.com/mcbridgeee/is373-group-course-reference/issues/6) | first version in [#15](https://github.com/mcbridgeee/is373-group-course-reference/pull/15); Dhruvi's version planned |
| Review queue, keyword vs. vector search, app skeleton and CI | Bridget | [#4](https://github.com/mcbridgeee/is373-group-course-reference/issues/4), [#7](https://github.com/mcbridgeee/is373-group-course-reference/issues/7), [#8](https://github.com/mcbridgeee/is373-group-course-reference/issues/8) | merged, checked in CI |

## Evaluation questions (Dhruvi, Dec 7)

For every answer we check: is it supported by the retrieved text, does the citation open the right GitHub file, were the right sections retrieved, and does it avoid inventing anything.

| Question | What to check | Result |
| --- | --- | --- |
| How do I create a Git branch? | Correct GitHub source retrieved | planned |
| How do I deploy using Docker? | Correct deployment documentation retrieved | planned |
| What is a pull request? | Relevant explanation and citation | planned |
| How do I configure HTTPS with Traefik? | Relevant hosting guide retrieved | planned |
| What is the university's grading policy for an unrelated course? | Says it doesn't have that information | planned |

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
