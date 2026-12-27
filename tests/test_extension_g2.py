# tests/test_extension_g2.py — la proprietà: lo stesso errore si legge uguale, da qualunque strada
from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_lo_stesso_errore_si_legge_uguale_nella_richiesta_e_nel_file() -> None:
    # lo stesso movimento, con tre campi sbagliati: prima da solo, poi come riga 2 di un file
    richiesta = client.post(
        "/api/ai/categorize", json={"description": "  ", "amount": "12,50", "currency": "euro"}
    )
    file = client.post(
        "/api/ai/movements/import",
        files={"file": ("e.csv", 'date,description,amount,currency\n2026-09-01,  ,"12,50",euro\n')},
    )

    # tutti e tre, ognuno con cosa c'era e cosa serviva, in una lingua che non è quella di Pydantic
    attesi = [
        {"field": "description", "received": "  ", "expected": "un testo non vuoto"},
        {
            "field": "amount",
            "received": "12,50",
            "expected": "un numero con il punto per i decimali, per esempio 87.40",
        },
        {
            "field": "currency",
            "received": "euro",
            "expected": "tre lettere maiuscole, per esempio EUR",
        },
    ]
    assert richiesta.status_code == 422 and richiesta.json()["details"] == attesi
    assert file.status_code == 200 and file.json()["imported_count"] == 0
    [problema] = file.json()["problems"]
    assert problema["row"] == 2 and problema["details"] == attesi
