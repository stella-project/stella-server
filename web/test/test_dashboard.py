import datetime

from app.dashboard import Dashboard
from app.extensions import db
from app.models import Feedback, Result, Session

DAY = datetime.datetime(2026, 4, 1, 12, 0, 0)


def _add_session(users, systems, clicks, interleave=True):
    session = Session(
        start=DAY,
        end=DAY + datetime.timedelta(minutes=5),
        site_id=users["site"].id,
        site_user=users["site"].id,
        system_ranking=systems["ranker"].id,
    )
    db.session.add(session)
    db.session.commit()
    db.session.add(
        Result(
            session_id=session.id,
            system_id=systems["ranker"].id,
            site_id=users["site"].id,
            type="RANK",
            q="query",
            q_date=DAY,
        )
    )
    db.session.add(
        Feedback(
            start=DAY,
            end=DAY,
            session_id=session.id,
            site_id=users["site"].id,
            interleave=interleave,
            clicks=clicks,
        )
    )
    db.session.commit()
    return session


def _click(type_=None, clicked=True):
    click = {"docid": "doc", "clicked": clicked, "date": "2026-04-01 12:01:00"}
    if type_ is not None:
        click["type"] = type_
    return click


def test_default_view_shows_first_system(users, systems):
    # No system selected (first GET of /dashboard): must still show data.
    _add_session(users, systems, {"1": _click("EXP"), "2": _click("BASE", clicked=False)})

    dash = Dashboard(users["admin"].id)

    assert dash.ranker.id == systems["ranker"].id
    assert len(dash.sessions) == 1
    assert dash.win == 1
    assert dash.num_clicks == 1


def test_clicks_without_type_do_not_blank_dashboard(users, systems):
    _add_session(users, systems, {"1": _click("EXP"), "2": _click("BASE", clicked=False)})
    _add_session(users, systems, {"1": _click()}, interleave=False)

    dash = Dashboard(users["admin"].id, systems["ranker"].id, users["site"].id)

    assert dash.win == 1
    assert dash.num_clicks == 1


def test_exclude_failed_interleavings(users, systems):
    _add_session(users, systems, {"1": _click("EXP"), "2": _click("BASE", clicked=False)})
    _add_session(users, systems, {"1": _click("EXP")})  # only EXP results shown

    included = Dashboard(users["admin"].id, systems["ranker"].id, users["site"].id)
    excluded = Dashboard(
        users["admin"].id,
        systems["ranker"].id,
        users["site"].id,
        exclude_failed_interleavings=True,
    )

    assert included.win == 2
    assert excluded.win == 1


def test_results_from_other_site_than_system_site(client, users, systems):
    # stella-app posts sessions under its own site name, which can differ from
    # the site the system was assigned to (e.g. seed-db + util/simulate.py).
    session = _add_session(users, systems, {"1": _click("EXP"), "2": _click("BASE", clicked=False)})
    other_site = users["admin"].id
    db.session.query(Result).filter_by(session_id=session.id).update({"site_id": other_site})
    db.session.commit()

    client.post("/auth/login", data={"email": users["admin"].email, "password": "pass"})
    response = client.post("/dashboard", data={"system": systems["ranker"].id, "submit": "Show results"})

    assert response.status_code == 200
    dash = Dashboard(users["admin"].id, systems["ranker"].id)
    assert len(dash.sessions) == 1
    assert dash.win == 1
