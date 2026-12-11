from datetime import timedelta
from uuid import UUID

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .config import settings
from .db import Base, engine, get_db
from .draw import ALGORITHM_VERSION, generate_loop
from .models import (
    AppSession, Assignment, Draw, Invitation, Party, PartyMember, PartyStatus,
    Role, User, WishlistItem, utcnow,
)
from . import notify
from .email_auth import router as email_auth_router
from .oauth import router as oauth_router
from .schemas import PartyCreate, ProfileUpdate, WishCreate, WishUpdate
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
app.include_router(email_auth_router, prefix="/api/v1")


@app.on_event("startup")
def startup():
    # Suitable for local development. Use Alembic migrations for production.
    Base.metadata.create_all(bind=engine)
    # create_all never alters existing tables, so add columns introduced after the first run.
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE parties ADD COLUMN IF NOT EXISTS reshuffle_count INTEGER NOT NULL DEFAULT 0"))
        conn.execute(text("ALTER TABLE assignments ADD COLUMN IF NOT EXISTS revealed_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE users ALTER COLUMN google_sub DROP NOT NULL"))


@app.get("/health")
def health():
    return {"status": "ok"}


def user_json(user: User):
    return {
        "id": str(user.id), "email": user.email, "name": user.name, "avatar_url": user.avatar_url,
        "created_at": user.created_at.isoformat(), "sign_in": "google" if user.google_sub else "email",
    }


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)):
    return user_json(user)


@app.patch("/api/v1/auth/me")
def update_me(
    data: ProfileUpdate, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    user.name = data.name
    db.commit()
    db.refresh(user)
    return user_json(user)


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
        "status": party.status.value, "member_count": count, "reshuffle_count": party.reshuffle_count or 0,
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
    if member.role == Role.ADMIN and party.status == PartyStatus.DRAWN:
        result["revealed_count"] = (
            db.query(func.count(Assignment.id)).join(Draw, Draw.id == Assignment.draw_id)
            .filter(Draw.party_id == party_id, Assignment.revealed_at.is_not(None)).scalar()
        )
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
    token: str, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user),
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
    for admin in party_people(db, party.id, admins_only=True):
        background.add_task(notify.joined_email, admin.email, admin.name, user.name, party.name, party.id, count + 1)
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


def party_people(db: Session, party_id: UUID, admins_only: bool = False):
    query = db.query(User).join(PartyMember, PartyMember.user_id == User.id).filter(PartyMember.party_id == party_id)
    if admins_only:
        query = query.filter(PartyMember.role == Role.ADMIN)
    return query.all()


def lock_party_for_admin(db: Session, party_id: UUID, user: User) -> Party:
    party = db.execute(select(Party).where(Party.id == party_id).with_for_update()).scalar_one_or_none()
    if not party:
        raise HTTPException(404, "Party not found")
    require_admin(db, party_id, user.id)
    return party


def current_draw(db: Session, party_id: UUID):
    return db.query(Draw).filter_by(party_id=party_id).first()


def save_draw(db: Session, party: Party, user: User, participants, avoid=None):
    mapping = generate_loop([member.id for member in participants], avoid=avoid)
    draw_record = Draw(party_id=party.id, initiated_by=user.id, algorithm_version=ALGORITHM_VERSION)
    db.add(draw_record)
    db.flush()
    for giver_id, receiver_id in mapping.items():
        db.add(Assignment(draw_id=draw_record.id, giver_member_id=giver_id, receiver_member_id=receiver_id))


def email_everyone(background: BackgroundTasks, db: Session, party: Party, send, **extra):
    for person in party_people(db, party.id):
        background.add_task(send, person.email, person.name, party.name, party.id, **extra)


@app.post("/api/v1/parties/{party_id}/draw")
def run_draw(
    party_id: UUID, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    party = lock_party_for_admin(db, party_id, user)
    if party.status not in (PartyStatus.OPEN, PartyStatus.LOCKED):
        raise HTTPException(409, "Party cannot be drawn")
    participants = db.query(PartyMember).filter_by(party_id=party_id).with_for_update().all()
    if len(participants) < 2:
        raise HTTPException(409, "At least two participants required")
    if current_draw(db, party_id):
        raise HTTPException(409, "Draw already exists")
    save_draw(db, party, user, participants)
    party.status = PartyStatus.DRAWN
    db.commit()
    email_everyone(background, db, party, notify.draw_email, reshuffle=False)
    return {"status": "DRAWN", "message": "The Secret Santa draw is complete."}


@app.post("/api/v1/parties/{party_id}/reshuffle")
def reshuffle_draw(
    party_id: UUID, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    party = lock_party_for_admin(db, party_id, user)
    old = current_draw(db, party_id)
    if party.status != PartyStatus.DRAWN or not old:
        raise HTTPException(409, "There is no draw to reshuffle")
    participants = db.query(PartyMember).filter_by(party_id=party_id).with_for_update().all()
    if len(participants) < 3:
        raise HTTPException(409, "A reshuffle needs at least three participants")
    previous = {a.giver_member_id: a.receiver_member_id for a in db.query(Assignment).filter_by(draw_id=old.id)}
    db.query(Assignment).filter_by(draw_id=old.id).delete()
    db.delete(old)
    db.flush()
    save_draw(db, party, user, participants, avoid=previous)
    party.reshuffle_count = (party.reshuffle_count or 0) + 1
    db.commit()
    email_everyone(background, db, party, notify.draw_email, reshuffle=True)
    return {"status": "DRAWN", "reshuffle_count": party.reshuffle_count, "message": "The draw was reshuffled."}


@app.post("/api/v1/parties/{party_id}/reopen")
def reopen_party(
    party_id: UUID, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user),
    _=Depends(check_origin),
):
    party = lock_party_for_admin(db, party_id, user)
    old = current_draw(db, party_id)
    if party.status != PartyStatus.DRAWN or not old:
        raise HTTPException(409, "Only a drawn party can be reopened")
    db.query(Assignment).filter_by(draw_id=old.id).delete()
    db.delete(old)
    party.status = PartyStatus.OPEN
    db.commit()
    email_everyone(background, db, party, notify.reopen_email)
    return {"status": "OPEN", "message": "The draw was cancelled and the party is open again."}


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
    if row[0].revealed_at is None:
        row[0].revealed_at = utcnow()
        db.commit()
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
