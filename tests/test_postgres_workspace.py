"""Integration test against a disposable PostgreSQL service, never production."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from masterpayroll import create_app, ensure_workspace
from masterpayroll.models import User, Workspace, Parametro, db


@pytest.mark.skipif(os.environ.get("PAYROLL_TEST_POSTGRES") != "1",
                    reason="Requires disposable PostgreSQL CI service")
def test_concurrent_workspace_initialization():
    url = os.environ["PAYROLL_TEST_DATABASE_URL"]
    assert url.startswith("postgresql+psycopg2://")
    assert url.endswith("/payroll_ci")
    app = create_app({"SQLALCHEMY_DATABASE_URI": url, "TESTING": True,
                      "ADMIN_USERNAME": "docente_ci", "ADMIN_PASSWORD": "ci-only-password"})
    with app.app_context():
        user_id = User.query.filter_by(username="docente_ci").one().id
        assert Workspace.query.filter_by(owner_id=user_id).count() == 0
    barrier = Barrier(4, timeout=30)

    def initialize():
        with app.app_context():
            user = db.session.get(User, user_id)
            barrier.wait()
            ws = ensure_workspace(user)
            ident = ws.id
            db.session.commit()
            return ident

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(lambda _: initialize(), range(4)))
    assert len(set(ids)) == 1
    with app.app_context():
        assert Workspace.query.filter_by(owner_id=user_id).count() == 1
        for code in ("AUDIT_2026_V4", "AUDIT_P1", "AUDIT_P2", "AUDIT_P3"):
            assert Parametro.query.filter_by(workspace_id=ids[0], codice=code).count() == 1
