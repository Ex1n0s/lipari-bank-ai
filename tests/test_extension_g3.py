import asyncio
from decimal import Decimal

import pytest
from sqlalchemy import text

from scripts import seed_accounts
from src.db.repos import MovementRepository
from src.db.session import AsyncSessionLocal
from tests.test_g3 import PRINCIPALE, client, tabelle_vuote  # noqa: F401


async def saldo_e_movimenti() -> tuple[Decimal, int]:
    async with AsyncSessionLocal() as s:
        riga = await s.execute(
            text(
                "SELECT balance, (SELECT COUNT(*) FROM movements WHERE account_id = a.id) "
                "FROM accounts a WHERE id = :id"
            ),
            {"id": PRINCIPALE},
        )
        saldo, quanti = riga.one()
        return saldo, quanti


async def test_il_saldo_e_i_movimenti_cambiano_insieme_o_non_cambiano(
    monkeypatch: pytest.MonkeyPatch,
):
    await seed_accounts.main()
    saldo_prima, quanti_prima = await saldo_e_movimenti()

    originale = MovementRepository.add
    chiamate = 0

    async def ogni_tanto_cade(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        nonlocal chiamate
        chiamate += 1
        if chiamate % 3 == 0:
            raise RuntimeError("cade fra le due scritture: il saldo è già cambiato")
        return await originale(self, *args, **kwargs)

    monkeypatch.setattr(MovementRepository, "add", ogni_tanto_cade)

    commissione = {"booking_date": "2026-09-01", "description": "Commissione", "amount": "-0.10"}
    async with client(raise_app_exceptions=False) as c:
        indirizzo = f"/api/ai/accounts/{PRINCIPALE}/movements"
        risposte = await asyncio.gather(*(c.post(indirizzo, json=commissione) for _ in range(10)))
    assert sorted(r.status_code for r in risposte) == [201] * 7 + [500] * 3

    saldo_dopo, quanti_dopo = await saldo_e_movimenti()
    assert quanti_dopo - quanti_prima == 7
    assert saldo_dopo - saldo_prima == Decimal("-0.70")
