from datetime import timedelta
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .db import Base, engine, get_db
from .draw import generate_derangement
from .models import (
    AppSession, Assignment, Draw, Invitation, Party, PartyMember, PartyStatus,
    Role, User, WishlistItem, utcnow,
)
from .oauth import router as oauth_router
from .schemas import PartyCreate, WishCreate, WishUpdate
from .security import COOKIE, check_origin, current_user, digest, secret

app = FastAPI(title="MerryMatch API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)
app.include_router(oauth_router, prefix="/api/v1")


@app.on_event("startup")
def startup():
    # Suitable for local development. Use Alembic migrations for production.
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": str(user.id), "email": user.email, "name": user.name, "avatar_url": user.avatar_url}


@app.post("/api/v1/auth/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    _=Depends(check_origin),
):
    raw = request.cookies.get(COOKIE)
    session = db.query(AppSession).filter_by(token_hash=digest(raw)).first()
    if session:
        session.revoked_at = utcnow()
        db.commit()
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


def membership(db: Session, party_id: UUID, user_id: UUID):
    return db.query(PartyMember).filter_by(party_id=party_id, user_id=user_id).first()


def require_admin(db: Session, party_id: UUID, user_id: UUID):
    member = membership(db, party_id, user_id)
    if not member or member.role != Role.ADMIN:
        raise HTTPException(403, "Party admin permission required")
    return member


def party_json(party: Party, count: int):
    return {
        "id": str(party.id), "name": party.name, "description": party.description,
        "event_date": party.event_date.isoformat(), "suggested_budget": float(party.suggested_budget),
        "currency": party.currency, "max_wishes": party.max_wishes, "max_members": party.max_members,
        "status": party.status.value, "member_count": count,
    }


@app.post("/api/v1/parties")
def create_party(
    data: PartyCreate, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    party = Party(created_by=user.id, **data.model_dump())
    db.add(party)
    db.flush()
    db.add(PartyMember(party_id=party.id, user_id=user.id, role=Role.ADMIN))
    db.commit()
    db.refresh(party)
    return party_json(party, 1)


@app.get("/api/v1/parties")
def list_parties(db: Session = Depends(get_db), user: User = Depends(current_user)):
    result = []
    for member in db.query(PartyMember).filter_by(user_id=user.id).all():
        party = db.get(Party, member.party_id)
        count = db.query(func.count(PartyMember.id)).filter_by(party_id=party.id).scalar()
        item = party_json(party, count)
        item["my_role"] = member.role.value
        result.append(item)
    return result


@app.get("/api/v1/parties/{party_id}")
def get_party(party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    party = db.get(Party, party_id)
    member = membership(db, party_id, user.id)
    if not party or not member:
        raise HTTPException(404, "Party not found")
    count = db.query(func.count(PartyMember.id)).filter_by(party_id=party.id).scalar()
    result = party_json(party, count)
    result["my_role"] = member.role.value
    return result


@app.get("/api/v1/parties/{party_id}/members")
def list_members(party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not membership(db, party_id, user.id):
        raise HTTPException(404, "Party not found")
    rows = (
        db.query(PartyMember, User)
        .join(User, User.id == PartyMember.user_id)
        .filter(PartyMember.party_id == party_id)
        .all()
    )
    return [
        {"member_id": str(member.id), "name": person.name, "avatar_url": person.avatar_url, "role": member.role.value}
        for member, person in rows
    ]


@app.post("/api/v1/parties/{party_id}/invitations")
def make_invitation(
    party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    party = db.get(Party, party_id)
    if not party:
        raise HTTPException(404, "Party not found")
    require_admin(db, party_id, user.id)
    if party.status != PartyStatus.OPEN:
        raise HTTPException(409, "Party is not open")
    raw_token = secret()
    invitation = Invitation(
        party_id=party_id, token_hash=digest(raw_token), created_by=user.id,
        expires_at=utcnow() + timedelta(days=settings.invite_ttl_days),
    )
    db.add(invitation)
    db.commit()
    return {"invite_url": f"{settings.frontend_url}/join/{raw_token}", "expires_at": invitation.expires_at}


@app.get("/api/v1/invitations/{token}")
def inspect_invitation(token: str, db: Session = Depends(get_db)):
    invitation = db.query(Invitation).filter_by(token_hash=digest(token)).first()
    if not invitation or invitation.revoked_at or invitation.expires_at <= utcnow():
        raise HTTPException(404, "Invitation invalid or expired")
    party = db.get(Party, invitation.party_id)
    if not party or party.status != PartyStatus.OPEN:
        raise HTTPException(409, "Party is not accepting members")
    return {
        "party_id": str(party.id), "party_name": party.name, "event_date": party.event_date.isoformat(),
        "suggested_budget": float(party.suggested_budget), "currency": party.currency,
    }


@app.post("/api/v1/invitations/{token}/join")
def join_invitation(
    token: str, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    invitation = db.execute(
        select(Invitation).where(Invitation.token_hash == digest(token)).with_for_update()
    ).scalar_one_or_none()
    if not invitation or invitation.revoked_at or invitation.expires_at <= utcnow():
        raise HTTPException(404, "Invitation invalid or expired")
    party = db.execute(select(Party).where(Party.id == invitation.party_id).with_for_update()).scalar_one()
    if party.status != PartyStatus.OPEN:
        raise HTTPException(409, "Party is not open")
    if membership(db, party.id, user.id):
        return {"party_id": str(party.id), "already_member": True}
    count = db.query(func.count(PartyMember.id)).filter_by(party_id=party.id).scalar()
    if party.max_members and count >= party.max_members:
        raise HTTPException(409, "Party is full")
    db.add(PartyMember(party_id=party.id, user_id=user.id, role=Role.MEMBER))
    invitation.use_count += 1
    db.commit()
    return {"party_id": str(party.id), "already_member": False}


def wish_json(wish: WishlistItem):
    return {
        "id": str(wish.id), "title": wish.title, "description": wish.description,
        "product_url": wish.product_url,
        "estimated_price": float(wish.estimated_price) if wish.estimated_price is not None else None,
        "priority": wish.priority,
    }


def validate_product_url(url):
    if url and not url.startswith(("https://", "http://")):
        raise HTTPException(422, "Product URL must use http or https")


@app.post("/api/v1/parties/{party_id}/wishlist")
def add_wish(
    party_id: UUID, data: WishCreate, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    member = membership(db, party_id, user.id)
    party = db.get(Party, party_id)
    if not member or not party:
        raise HTTPException(404, "Party not found")
    if party.status in (PartyStatus.DRAWN, PartyStatus.COMPLETED, PartyStatus.CANCELLED):
        raise HTTPException(409, "Wishlist locked")
    count = db.query(func.count(WishlistItem.id)).filter_by(member_id=member.id).scalar()
    if count >= party.max_wishes:
        raise HTTPException(409, f"Wishlist limit is {party.max_wishes}")
    validate_product_url(data.product_url)
    wish = WishlistItem(member_id=member.id, **data.model_dump())
    db.add(wish)
    db.commit()
    db.refresh(wish)
    return wish_json(wish)


@app.get("/api/v1/parties/{party_id}/wishlist/me")
def own_wishlist(party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    member = membership(db, party_id, user.id)
    if not member:
        raise HTTPException(404, "Party not found")
    return [wish_json(wish) for wish in db.query(WishlistItem).filter_by(member_id=member.id).all()]


@app.patch("/api/v1/wishlist/{item_id}")
def update_wish(
    item_id: UUID, data: WishUpdate, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    item = db.get(WishlistItem, item_id)
    if not item:
        raise HTTPException(404, "Wish not found")
    member = db.get(PartyMember, item.member_id)
    party = db.get(Party, member.party_id)
    if member.user_id != user.id:
        raise HTTPException(403, "You can only edit your own wishlist")
    if party.status in (PartyStatus.DRAWN, PartyStatus.COMPLETED, PartyStatus.CANCELLED):
        raise HTTPException(409, "Wishlist is locked")
    changes = data.model_dump(exclude_unset=True)
    validate_product_url(changes.get("product_url"))
    for key, value in changes.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return wish_json(item)


@app.delete("/api/v1/wishlist/{item_id}")
def delete_wish(
    item_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    item = db.get(WishlistItem, item_id)
    if not item:
        raise HTTPException(404, "Wish not found")
    member = db.get(PartyMember, item.member_id)
    party = db.get(Party, member.party_id)
    if member.user_id != user.id:
        raise HTTPException(403, "You can only delete your own wishlist")
    if party.status in (PartyStatus.DRAWN, PartyStatus.COMPLETED, PartyStatus.CANCELLED):
        raise HTTPException(409, "Wishlist is locked")
    db.delete(item)
    db.commit()
    return {"ok": True}


@app.post("/api/v1/parties/{party_id}/draw")
def run_draw(
    party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    party = db.execute(select(Party).where(Party.id == party_id).with_for_update()).scalar_one_or_none()
    if not party:
        raise HTTPException(404, "Party not found")
    require_admin(db, party_id, user.id)
    if party.status not in (PartyStatus.OPEN, PartyStatus.LOCKED):
        raise HTTPException(409, "Party cannot be drawn")
    participants = db.query(PartyMember).filter_by(party_id=party_id).with_for_update().all()
    if len(participants) < 2:
        raise HTTPException(409, "At least two participants required")
    if db.query(Draw).filter_by(party_id=party_id).first():
        raise HTTPException(409, "Draw already exists")
    mapping = generate_derangement([member.id for member in participants])
    draw_record = Draw(party_id=party_id, initiated_by=user.id)
    db.add(draw_record)
    db.flush()
    for giver_id, receiver_id in mapping.items():
        db.add(Assignment(draw_id=draw_record.id, giver_member_id=giver_id, receiver_member_id=receiver_id))
    party.status = PartyStatus.DRAWN
    db.commit()
    return {"status": "DRAWN", "message": "The Secret Santa draw is complete."}


@app.get("/api/v1/parties/{party_id}/assignments/me")
def my_assignment(party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    member = membership(db, party_id, user.id)
    if not member:
        raise HTTPException(404, "Party not found")
    row = (
        db.query(Assignment, PartyMember, User)
        .join(Draw, Draw.id == Assignment.draw_id)
        .join(PartyMember, PartyMember.id == Assignment.receiver_member_id)
        .join(User, User.id == PartyMember.user_id)
        .filter(Draw.party_id == party_id, Assignment.giver_member_id == member.id)
        .first()
    )
    if not row:
        raise HTTPException(404, "Assignment not available yet")
    return {"recipient": {"name": row[2].name, "avatar_url": row[2].avatar_url}}


@app.get("/api/v1/parties/{party_id}/assignments/me/wishlist")
def assigned_wishlist(party_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    member = membership(db, party_id, user.id)
    if not member:
        raise HTTPException(404, "Party not found")
    assignment = (
        db.query(Assignment).join(Draw, Draw.id == Assignment.draw_id)
        .filter(Draw.party_id == party_id, Assignment.giver_member_id == member.id).first()
    )
    if not assignment:
        raise HTTPException(404, "Assignment not available yet")
    return [
        wish_json(wish)
        for wish in db.query(WishlistItem).filter_by(member_id=assignment.receiver_member_id).all()
    ]
