# Front matter blocks for the corpus docs

Paste each block at the very top of its file in `corpus/`, followed by the doc body.

Notes on the values:

- `last_updated` is 2026-12-04, the date shown on your docs. Change it whenever a fact in the doc changes.
- `review_by` (2027-01-31) is a placeholder. Pick the date by which you will re-read each time-sensitive doc.
- Keep dates unquoted, as `YYYY-MM-DD`. The validator reads them as text, but other YAML tools may turn them into timestamps.
- Quote a title if it contains a colon, for example `title: "Plans: what you get"`.
- `privacy` is a draft because no privacy policy or terms exist yet. Switch it to `published` once the text has been reviewed.
- You mentioned about 12 docs and nine are listed here. For the rest, copy the template at the end and pick the closest topic.

## overview.md

```yaml
---
doc_id: overview
title: College Diary overview
status: published
topic: overview
summary: What College Diary is, who it is for, and what it covers.
last_updated: 2026-12-04
---
```

## roles.md

```yaml
---
doc_id: roles
title: Roles and permissions
status: published
topic: roles
summary: Which user roles exist and what each one can do.
last_updated: 2026-12-04
---
```

## feature-status.md

```yaml
---
doc_id: feature-status
title: Feature availability
status: published
topic: features
summary: Which features are available, and which are not available yet.
last_updated: 2026-12-04
time_sensitive: true
review_by: 2027-01-31
---
```

## pricing.md

```yaml
---
doc_id: pricing
title: Plans and pricing
status: published
topic: pricing
summary: What each plan costs, its limits, and what it includes.
last_updated: 2026-12-04
time_sensitive: true
review_by: 2027-01-31
---
```

## onboarding.md

```yaml
---
doc_id: onboarding
title: Getting started
status: published
topic: onboarding
summary: How a college signs up, starts the free trial, and gets set up.
last_updated: 2026-12-04
time_sensitive: true
review_by: 2027-01-31
---
```

## security.md

```yaml
---
doc_id: security
title: Security and data hosting
status: published
topic: security
summary: Where data is hosted, how it is protected, and how backups work.
last_updated: 2026-12-04
---
```

## privacy.md

```yaml
---
doc_id: privacy
title: Privacy
status: draft
topic: privacy
summary: How College Diary handles data and which privacy documents exist.
last_updated: 2026-12-04
time_sensitive: true
review_by: 2027-01-31
---
```

## support.md

```yaml
---
doc_id: support
title: Support
status: published
topic: support
summary: Support channels, response times by plan, and onboarding help.
last_updated: 2026-12-04
---
```

## faq.md

```yaml
---
doc_id: faq
title: Frequently asked questions
status: published
topic: faq
summary: Short answers to common questions from colleges evaluating College Diary.
last_updated: 2026-12-04
time_sensitive: true
review_by: 2027-01-31
---
```

## Template for any other doc

```yaml
---
doc_id: short-lowercase-name
title: Plain title shown to visitors
status: draft
topic: overview
summary: One sentence on the questions this doc answers.
last_updated: 2026-12-17
---
```

Allowed topics: overview, roles, features, pricing, onboarding, security, privacy, support, faq. Add `time_sensitive: true` and a `review_by` date if the doc repeats facts that change.
