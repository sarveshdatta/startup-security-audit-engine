"""Property-based test for unauthenticated denial (Task 2.2).

Feature: startup-security-audit-engine, Property 8: Unauthenticated requests are
denied protected data. For any request without a valid session, protected
audit-data access is denied.

The unit under test is ``AuthService.require_session``, the guard the API uses
to gate protected audit-data access. It is configured with a key resolver that
holds no keys, so no generated credential can constitute a valid session;
therefore every request must be denied with an AuthenticationError.

**Validates: Requirements 1.3**
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.core.security import AuthConfig, AuthenticationError, JwtValidator
from app.services.auth_service import AuthService

ISSUER = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_example"


class _NoKeysResolver:
    """A signing-key resolver that can resolve no keys (denies everything)."""

    def get_key(self, kid: str) -> Any:
        raise KeyError(kid)


_SERVICE = AuthService(JwtValidator(_NoKeysResolver(), AuthConfig(issuer=ISSUER)))

# Arbitrary Authorization-header values that never constitute a valid session:
# absent headers, raw garbage, Bearer-with-garbage, and other auth schemes.
_AUTH_SCHEMES = ["Basic", "Token", "DPoP", "bearer", "BEARER", "Negotiate"]
_header_values = st.one_of(
    st.none(),
    st.text(),
    st.text().map(lambda t: f"Bearer {t}"),
    st.tuples(st.sampled_from(_AUTH_SCHEMES), st.text()).map(
        lambda pair: f"{pair[0]} {pair[1]}"
    ),
)


@given(header=_header_values)
def test_unauthenticated_requests_are_denied(header: str | None) -> None:
    with pytest.raises(AuthenticationError):
        _SERVICE.require_session(header)
