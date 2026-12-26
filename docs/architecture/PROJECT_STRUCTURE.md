# Project structure and boundaries

The workspace contains two independently built applications. Keep dependencies, generated output,
tests and runtime data inside their owning application.

```text
backend/
  app/api/v1/endpoints/      HTTP contracts and permission checks
  app/schemas/              Request validation and response schemas
  app/services/             Business rules, selection and scoring
  app/repositories/         Reusable database queries
  app/models/               Database entities
  app/db/                   Engine, sessions and shared database types
  app/tnpsc/                Canonical previous-year ingestion
  app/tnpsc_scraper/         Discovery and scraping integration
  app/workers/              Background jobs
  app/scripts/              Administrative commands
  alembic/versions/         Ordered schema migrations
  tests/                    Isolated backend tests
frontend/
  src/features/mock-tests/pages/  Discovery, instructions, runner and results
  src/pages/                Existing application screens
  src/components/           Shared interface components
  src/services/api/         Domain-specific HTTP clients
  src/types/                Domain contracts
  src/routes/               Route composition
  src/config/               Navigation configuration
  src/contexts/             Workspace and presentation state
  src/i18n/                 Language resources
  src/__tests__/            Interface regression tests
infrastructure/             Database and infrastructure configuration
scripts/                    Repository-wide operational commands
docs/architecture/          System design and ownership
docs/guides/                Operational instructions
docs/reports/               Dated findings and validation evidence
```

New user-facing domains should use `src/features/<domain>/`. Routes compose those domains;
shared components must not depend on feature pages. API calls belong in `services/api`, and
business decisions must be enforced on the backend even when the interface validates inputs.

Do not delete migrations, operational scripts, or test-referenced legacy screens based only on
their absence from navigation. Review imports, API registrations, tests, deployment files and
data ownership first. The existing dormant account and administrator screens need a separate
product decision because the active application currently uses a shared learner identity.

Generated caches, virtual environments, build output and local OCR staging data are ignored.
The root has no Node package; its misplaced Vite cache has been removed. Frontend dependencies
belong under `frontend/node_modules/`.
