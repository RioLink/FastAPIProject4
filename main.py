from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import date

app = FastAPI(title="Board Games Tournament Manager")


tournaments = []
players = []
matches = []

tournament_id_seq = 1
player_id_seq = 1
match_id_seq = 1



# ---------- Tournament ----------

class TournamentBase(BaseModel):
    name: str = Field(..., min_length=5, max_length=100)
    game: str
    date: date
    max_players: int = Field(..., ge=2, le=100)


class TournamentCreate(TournamentBase):
    pass


class TournamentResponse(TournamentBase):
    id: int
    player_ids: List[int]
    match_ids: List[int]


# ---------- Player ----------

class PlayerCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    score: float = Field(default=0, ge=0)


class PlayerResponse(PlayerCreate):
    id: int


class PlayerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=50)
    score: Optional[float] = Field(None, ge=0)


# ---------- Match ----------

class MatchCreate(BaseModel):
    tournament_id: int
    player1_id: int
    player2_id: int
    player1_score: float = Field(ge=0)
    player2_score: float = Field(ge=0)


class MatchResponse(MatchCreate):
    id: int
    winner_id: Optional[int]


# Task 1


@app.post("/tournaments/", response_model=TournamentResponse)
def create_tournament(tournament: TournamentCreate):
    global tournament_id_seq

    new_tournament = {
        "id": tournament_id_seq,
        **tournament.dict(),
        "player_ids": [],
        "match_ids": []
    }
    tournaments.append(new_tournament)
    tournament_id_seq += 1
    return new_tournament


@app.get("/tournaments/", response_model=List[TournamentResponse])
def get_tournaments(game: Optional[str] = Query(None)):
    if game:
        return [t for t in tournaments if t["game"] == game]
    return tournaments


@app.get("/tournaments/{tournament_id}", response_model=TournamentResponse)
def get_tournament(tournament_id: int):
    for t in tournaments:
        if t["id"] == tournament_id:
            return t
    raise HTTPException(404, "Tournament not found")


@app.put("/tournaments/{tournament_id}", response_model=TournamentResponse)
def update_tournament(tournament_id: int, data: TournamentCreate):
    for t in tournaments:
        if t["id"] == tournament_id:
            t.update(data.dict())
            return t
    raise HTTPException(404, "Tournament not found")


@app.delete("/tournaments/{tournament_id}")
def delete_tournament(tournament_id: int):
    global matches
    for i, t in enumerate(tournaments):
        if t["id"] == tournament_id:
            matches = [m for m in matches if m["tournament_id"] != tournament_id]
            tournaments.pop(i)
            return {"message": "Tournament deleted"}
    raise HTTPException(404, "Tournament not found")


# Task 2


@app.post("/players/", response_model=PlayerResponse)
def add_player(player: PlayerCreate):
    global player_id_seq
    new_player = {"id": player_id_seq, **player.dict()}
    players.append(new_player)
    player_id_seq += 1
    return new_player


@app.get("/players/", response_model=List[PlayerResponse])
def get_players(
    min_score: Optional[float] = Query(None, ge=0),
    name: Optional[str] = Query(None)
):
    result = players
    if min_score is not None:
        result = [p for p in result if p["score"] >= min_score]
    if name:
        result = [p for p in result if name.lower() in p["name"].lower()]
    return result


@app.put("/players/{player_id}", response_model=PlayerResponse)
def update_player(player_id: int, data: PlayerUpdate):
    for p in players:
        if p["id"] == player_id:
            p.update(data.dict(exclude_unset=True))
            return p
    raise HTTPException(404, "Player not found")


@app.delete("/players/{player_id}")
def delete_player(player_id: int):
    global matches
    for i, p in enumerate(players):
        if p["id"] == player_id:
            matches = [
                m for m in matches
                if m["player1_id"] != player_id and m["player2_id"] != player_id
            ]
            players.pop(i)
            return {"message": "Player deleted"}
    raise HTTPException(404, "Player not found")


# Task 3


@app.post("/tournaments/{tournament_id}/players/{player_id}")
def add_player_to_tournament(tournament_id: int, player_id: int):
    tournament = next((t for t in tournaments if t["id"] == tournament_id), None)
    player = next((p for p in players if p["id"] == player_id), None)

    if not tournament or not player:
        raise HTTPException(404, "Tournament or player not found")

    if player_id in tournament["player_ids"]:
        raise HTTPException(400, "Player already added")

    if len(tournament["player_ids"]) >= tournament["max_players"]:
        raise HTTPException(400, "Tournament is full")

    tournament["player_ids"].append(player_id)
    return {"message": "Player added to tournament"}


@app.delete("/tournaments/{tournament_id}/players/{player_id}")
def remove_player_from_tournament(tournament_id: int, player_id: int):
    for t in tournaments:
        if t["id"] == tournament_id:
            if player_id in t["player_ids"]:
                t["player_ids"].remove(player_id)
                return {"message": "Player removed"}
    raise HTTPException(404, "Tournament or player not found")


# Task 4

@app.post("/matches/", response_model=MatchResponse)
def add_match(match: MatchCreate):
    global match_id_seq

    tournament = next((t for t in tournaments if t["id"] == match.tournament_id), None)
    if not tournament:
        raise HTTPException(404, "Tournament not found")

    if match.player1_id not in tournament["player_ids"] or match.player2_id not in tournament["player_ids"]:
        raise HTTPException(400, "Players not registered in tournament")

    winner_id = None
    if match.player1_score > match.player2_score:
        winner_id = match.player1_id
    elif match.player2_score > match.player1_score:
        winner_id = match.player2_id

    new_match = {
        "id": match_id_seq,
        **match.dict(),
        "winner_id": winner_id
    }

    matches.append(new_match)
    tournament["match_ids"].append(match_id_seq)
    match_id_seq += 1
    return new_match


@app.get("/tournaments/{tournament_id}/matches/", response_model=List[MatchResponse])
def get_matches_by_tournament(tournament_id: int):
    return [m for m in matches if m["tournament_id"] == tournament_id]


# Task 5

@app.get("/tournaments/{tournament_id}/standings/")
def tournament_standings(tournament_id: int):
    tournament = next((t for t in tournaments if t["id"] == tournament_id), None)
    if not tournament:
        raise HTTPException(404, "Tournament not found")

    scores = {pid: 0 for pid in tournament["player_ids"]}

    for m in matches:
        if m["tournament_id"] == tournament_id:
            scores[m["player1_id"]] += m["player1_score"]
            scores[m["player2_id"]] += m["player2_score"]

    result = [
        {"player_id": pid, "score": score}
        for pid, score in scores.items()
    ]

    return sorted(result, key=lambda x: x["score"], reverse=True)
