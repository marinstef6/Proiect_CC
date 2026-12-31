#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:30080}"

python3 - "$BASE_URL" <<'PY'
import sys
import json
import secrets
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = sys.argv[1].rstrip("/") + "/api"

host = secrets.token_hex(32)
guest = secrets.token_hex(32)

def api(path, participant, payload=None, expected=200):
    headers = {
        "X-Participant-ID": participant
    }

    body = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode()

    request = Request(
        BASE + path,
        data=body,
        headers=headers,
        method="POST" if payload is not None else "GET"
    )

    try:
        with urlopen(request, timeout=10) as response:
            status = response.status
            result = json.loads(response.read())

    except HTTPError as error:
        status = error.code
        result = json.loads(error.read())

    assert status == expected, (
        f"{path}: asteptat {expected}, primit {status}: {result}"
    )

    return result


# 1. Verificare backend
info = api("/info", host)

assert info["fault_mode"] == "none"
print("[PASS] Backend disponibil:", info["version"])


# 2. Creare camera
room = api("/rooms", host, {
    "name": "Smoke Test",
    "nickname": "Gazda Test"
})

code = room["code"]
path = "/rooms/" + code

print("[PASS] Camera creata:", code)


# 3. Al doilea participant
api(path + "/join", guest, {
    "nickname": "Participant Test"
})

state = api(path, host)

assert state["participant_count"] == 2
assert state["is_host"] is True

print("[PASS] Doi participanti in camera")


# 4. Adaugare filme
movie1 = api(path + "/movies", host, {
    "title": "Interstellar",
    "genre": "SF",
    "release_year": 2014,
    "duration_minutes": 169,
    "round_number": 1
})

movie2 = api(path + "/movies", guest, {
    "title": "Inception",
    "genre": "SF",
    "release_year": 2010,
    "duration_minutes": 148,
    "round_number": 1
})

temp = api(path + "/movies", host, {
    "title": "Film temporar",
    "round_number": 1
})

state = api(path, host)

assert len(state["movies"]) == 3

film = next(m for m in state["movies"] if m["id"] == movie1["id"])

assert film["genre"] == "SF"
assert film["release_year"] == 2014
assert film["duration_minutes"] == 169
assert film["proposed_by_name"] == "Gazda Test"

print("[PASS] Filme adaugate cu detalii")


# 5. Stergere inainte de votare
api(
    path + f"/movies/{temp['id']}/delete",
    host,
    {"round_number": 1}
)

assert len(api(path, host)["movies"]) == 2

print("[PASS] Stergere propunere")


# 6. Un singur vot per participant
for _ in range(2):
    api(
        path + f"/movies/{movie1['id']}/vote",
        host,
        {"round_number": 1}
    )

state = api(path, host)

assert sum(m["votes"] for m in state["movies"]) == 1

print("[PASS] Votul repetat nu este duplicat")


# 7. Schimbare vot
api(
    path + f"/movies/{movie2['id']}/vote",
    host,
    {"round_number": 1}
)

state = api(path, host)

assert state["my_vote"] == movie2["id"]
assert sum(m["votes"] for m in state["movies"]) == 1

print("[PASS] Schimbare vot")


# 8. Stergerea dupa votare este interzisa
api(
    path + f"/movies/{movie2['id']}/delete",
    host,
    {"round_number": 1},
    expected=409
)

print("[PASS] Stergere blocata dupa primul vot")


# 9. Egalitate
api(
    path + f"/movies/{movie1['id']}/vote",
    guest,
    {"round_number": 1}
)

state = api(path, host)

assert state["voted_count"] == 2
assert len(state["tie_candidates"]) == 2

print("[PASS] Egalitate si progres votare")


# 10. Participantul nu poate inchide votarea
api(
    path + "/close",
    guest,
    {"round_number": 1},
    expected=403
)

print("[PASS] Restrictii pentru participanti")


# 11. Gazda inchide votarea
api(path + "/close", host, {
    "round_number": 1
})

assert api(path, host)["room"]["voting_closed"]

print("[PASS] Inchidere votare")


# 12. Alegere castigator
api(path + "/winner", host, {
    "movie_id": movie1["id"],
    "round_number": 1
})

state = api(path, host)

assert state["winner"]["id"] == movie1["id"]

print("[PASS] Castigator stabilit")


# 13. Runda noua
api(path + "/new-round", host, {
    "round_number": 1
})

state = api(path, host)

assert state["room"]["round_number"] == 2
assert state["room"]["voting_closed"] is False
assert state["voted_count"] == 0
assert state["participant_count"] == 2
assert len(state["movies"]) == 2
assert all(m["votes"] == 0 for m in state["movies"])

print("[PASS] Runda noua si resetare voturi")

print("\nTOATE CELE 13 VERIFICARI AU TRECUT.")
PY
