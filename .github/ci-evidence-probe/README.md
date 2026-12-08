# CI evidence failure probe fixture

Isolated Maven module used only by `.github/workflows/ci-evidence-failure-probe.yml`
(`workflow_dispatch`). It intentionally fails one JUnit test so maintainers can verify:

1. Surefire XML is still preserved after `bash -e` / non-zero `mvn test`
2. Job Summary reports `failed`
3. The probe job gate remains failed

This fixture is **not** wired into the default `Test` workflow and does not change
SmartORM product test selection or assertions.