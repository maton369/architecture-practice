"""実catalog由来のERが、FKのNULL許可と子側の一意性を表現するか確認する."""

from scripts.schema_docs import render


def test_relationship_cardinality_from_constraints() -> None:
    """未認証sessionの任意の親と、利用者ごと最大1 membershipを区別する."""
    _, diagram = render()
    assert 'users ||--o| memberships : "所属"' in diagram
    assert 'users |o..o{ sessions : "所属"' in diagram
    assert 'employees ||..o{ attendance : "所属"' in diagram
