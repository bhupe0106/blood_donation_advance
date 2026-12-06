# LifeLink AI documentation

This documentation describes the implementation in this repository. It does not
claim clinical, regulatory or legal certification. Clinical use requires expert
review and local approvals.

## Start here

| Document | Audience | Purpose |
| --- | --- | --- |
| [README](../README.md) | everyone | Quickstart, stack, verified status |
| [AGENTS](../AGENTS.md) | contributors | Working conventions and safety invariants |
| [PRD](product/PRD.md) | product/engineering | Scope, roles, requirements, acceptance |
| [Architecture](architecture/overview.md) | engineering | System design and data flows |
| [Database schema](architecture/database-schema.md) | engineering | Tables, relationships, constraints |
| [API](architecture/api.md) | frontend/integration | Endpoints, errors, pagination, WebSockets |
| [Authentication](architecture/auth.md) | engineering/security | JWT, refresh cookie, MFA, RBAC |
| [Matching](architecture/matching.md) | clinical/product/engineering | Ranking rules and safeguards |
| [UI/UX](architecture/ui-ux.md) | design/frontend | Design system, layouts, accessibility |
| [Threat model](security/threat-model.md) | security/engineering | Assets, threats, controls, residual risk |
| [Privacy](security/privacy.md) | privacy/legal/engineering | Data categories, consent, retention |
| [Setup](operations/setup.md) | developers | Local installation |
| [Deployment](operations/deployment.md) | operators | Containers, TLS, runtime |
| [Testing](operations/testing.md) | contributors | Test strategy and commands |
| [Troubleshooting](operations/troubleshooting.md) | support/operators | Common failures |
| [Roadmap](product/roadmap.md) | everyone | Sequenced future work |
| [Progress](operations/progress.md) | everyone | What is implemented and verified |
| [Limitations](operations/limitations.md) | everyone | Honest boundaries |
| [Production readiness](operations/production-readiness.md) | leadership | Go-live gates |

## Status language

- **Implemented** — code and migrations exist.
- **Verified locally** — checks/tests were run in this repository.
- **Not verified** — authored but not executed here (for example Docker).
- **Requires expert review** — clinical, privacy or legal validation is pending.
- **Out of scope** — deliberately not built.

## Safety statement

LifeLink AI coordinates blood donation and verified requests. It is not an
emergency dispatch service, does not guarantee blood availability, does not
diagnose or treat, and does not determine donor eligibility. In an emergency,
call local emergency services (India: 108 or 112).
