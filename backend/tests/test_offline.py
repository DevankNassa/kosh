"""With no internet, the bundled snapshot is enough to run the demo."""

from kosh.analytics.portfolio import build_portfolio
from kosh.demo.seed import seed_demo
from kosh.marketdata import amfi, nse, refresh
from kosh.models import Client


def _boom(*a, **k):
    raise OSError("offline")


def test_snapshot_fallback_runs_demo(session, monkeypatch):
    monkeypatch.setattr(amfi, "fetch_latest", _boom)
    monkeypatch.setattr(nse, "fetch_latest_bhavcopies", _boom)
    monkeypatch.setattr(nse, "fetch_sectors", lambda: {})
    monkeypatch.setattr(nse, "fetch_corporate_actions", _boom)
    st = refresh.refresh_market_data(session)
    assert st["snapshot"]["ok"]
    seed_demo(session)
    clients = session.query(Client).all()
    assert len(clients) == 8
    for c in clients:
        p = build_portfolio(session, c)
        assert p.value > 0
        assert all(h.quote is not None for h in p.holdings)


def _offline_then_drop(session, monkeypatch, isins):
    """Snapshot data, minus some demo bonds: like a live refresh where those
    bonds didn't trade recently."""
    from kosh.models import Instrument, Price

    monkeypatch.setattr(amfi, "fetch_latest", _boom)
    monkeypatch.setattr(nse, "fetch_latest_bhavcopies", _boom)
    monkeypatch.setattr(nse, "fetch_sectors", lambda: {})
    monkeypatch.setattr(nse, "fetch_corporate_actions", _boom)
    refresh.refresh_market_data(session)
    session.query(Price).filter(Price.isin.in_(isins)).delete(synchronize_session=False)
    session.query(Instrument).filter(Instrument.isin.in_(isins)).delete(synchronize_session=False)
    session.flush()


def test_seed_demo_uses_snapshot_for_bonds_missing_from_live_data(session, monkeypatch):
    from kosh.demo.seed import BONDS

    gone = [BONDS["IRFC28"], BONDS["REC27TF"], BONDS["ABCL33"]]
    _offline_then_drop(session, monkeypatch, gone)
    seed_demo(session)
    clients = session.query(Client).all()
    assert len(clients) == 8
    held = set()
    for c in clients:
        p = build_portfolio(session, c)
        assert p.value > 0
        assert all(h.quote is not None for h in p.holdings)
        held |= {h.instrument.isin for h in p.holdings}
    assert set(gone) <= held


def test_seed_demo_skips_instruments_with_no_data_anywhere(session, monkeypatch):
    from kosh.demo import seed
    from kosh.demo.seed import BONDS
    from kosh.models import Transaction

    gone = [BONDS["IRFC28"], BONDS["REC27TF"]]
    _offline_then_drop(session, monkeypatch, gone)
    monkeypatch.setattr(refresh, "load_snapshot_instruments", lambda s, isins: [])
    seed.seed_demo(session)
    assert session.query(Client).count() == 8
    assert session.query(Transaction).filter(Transaction.isin.in_(gone)).count() == 0
