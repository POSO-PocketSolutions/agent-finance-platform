from agent_finance.db import connect, initialize_database
from agent_finance.demo import seed_demo


PRIVATE_TERMS = {
    "real person name",
    "real bank name",
    "real account number",
    "[private home path]",
}


def test_seed_demo_creates_synthetic_finance_workspace(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)

    result = seed_demo(database_path)

    assert result == {"accounts": 3, "transactions": 8, "events": 3}
    with connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 3
        assert connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 8
        assert connection.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 3


def test_seed_demo_is_idempotent(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)

    first = seed_demo(database_path)
    second = seed_demo(database_path)

    assert second == first
    with connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 8


def test_demo_content_contains_no_known_private_terms(tmp_path):
    database_path = tmp_path / "demo.sqlite"
    initialize_database(database_path)
    seed_demo(database_path)

    with connect(database_path) as connection:
        dump = "\n".join(connection.iterdump()).lower()

    assert not PRIVATE_TERMS.intersection(term for term in PRIVATE_TERMS if term in dump)
