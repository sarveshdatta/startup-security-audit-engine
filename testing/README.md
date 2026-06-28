# testing

Shared test utilities, property-based-test generators, and fixtures reused
across packages.

Property-based testing uses **Hypothesis** (Python) and **fast-check**
(TypeScript). The Python generators for findings, severities, providers, and
related domain types live in `generators.py` and are referenced by per-milestone
property tests. Scaffolding generators for tenants and raw inputs are included
and filled in as their contracts land (Tenant in Milestone 3, the input
contract in Milestone 6).

## Layout

| Path             | Purpose                                                     |
| ---------------- | ----------------------------------------------------------- |
| `generators.py`  | Hypothesis strategies for the shared domain contracts        |
| `tests/`         | Smoke tests for the generators themselves                   |

## Usage

```python
from hypothesis import given
from testing.generators import findings, severities

@given(findings(provider=None, severity=None))
def test_example(finding):
    assert 0 <= finding.severity.rank <= 4
```

The module is importable from any package because the repository root is on the
test `pythonpath`.
