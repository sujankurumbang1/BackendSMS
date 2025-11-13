from __future__ import annotations

import hashlib
import os
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import engine, get_session
from models import Base, Contact, ContactCategory, History, Settings, TaskStatus, User
from schemas import (
    ContactCategoryCreate,
    ContactCategoryRead,
    ContactCategoryUpdate,
    ContactCreate,
    ContactRead,
    ContactUpdate,
    HistoryCreate,
    HistoryRead,
    SettingsRead,
    SettingsUpdate,
    Token,
    TokenData,
    UserCreate,
    UserRead,
    UserUpdate,
)

SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")
ALGORITHM = os.getenv("TOKEN_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token")

app = FastAPI(title="Bulk SMS API", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=False,  # Set to False when using allow_origins=["*"]
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _verify_password(plain_password: str, hashed_password: str) -> bool:
    return _hash_password(plain_password) == hashed_password


def _get_user_by_username(username: str, db: Session) -> Optional[User]:
    return db.query(User).filter(User.username == username).one_or_none()


def _authenticate_user(db: Session, username: str, password: str) -> Optional[User]:
    user = _get_user_by_username(username, db)
    if not user:
        return None
    if not _verify_password(password, user.password_hash):
        return None
    return user


def _create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_session),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError as exc:
        raise credentials_exception from exc

    user = _get_user_by_username(token_data.username, db) if token_data.username else None
    if user is None:
        raise credentials_exception
    return user


# ======================
# Authentication
# ======================
@app.post("/token", response_model=Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_session),
) -> Token:
    user = _authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = _create_access_token(data={"sub": user.username})
    return Token(access_token=access_token, token_type="bearer")


# ======================
# Users
# ======================
@app.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> User:
    user = User(username=payload.username, password_hash=_hash_password(payload.password), remarks=payload.remarks)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists") from exc
    db.refresh(user)
    return user


@app.get("/users", response_model=List[UserRead])
def list_users(
    search: Optional[str] = Query(None, description="Filter by username (case-insensitive partial match)"),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> List[User]:
    query = db.query(User)
    if search:
        query = query.filter(User.username.ilike(f"%{search}%"))
    return query.order_by(User.id.asc()).all()


def _get_user_or_404(user_id: int, db: Session) -> User:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@app.get("/users/{user_id}", response_model=UserRead)
def get_user(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> User:
    return _get_user_or_404(user_id, db)


@app.put("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> User:
    user = _get_user_or_404(user_id, db)
    if payload.remarks is not None:
        user.remarks = payload.remarks
    if payload.password:
        user.password_hash = _hash_password(payload.password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    user = _get_user_or_404(user_id, db)
    db.delete(user)
    db.commit()


# ======================
# Contact Categories
# ======================
def _get_category_or_404(category_id: int, db: Session) -> ContactCategory:
    category = db.get(ContactCategory, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return category


@app.post("/categories", response_model=ContactCategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: ContactCategoryCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ContactCategory:
    category = ContactCategory(**payload.model_dump())
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category title already exists") from exc
    db.refresh(category)
    return category


@app.get("/categories", response_model=List[ContactCategoryRead])
def list_categories(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> List[ContactCategory]:
    return db.query(ContactCategory).order_by(ContactCategory.title.asc()).all()


@app.get("/categories/{category_id}", response_model=ContactCategoryRead)
def get_category(
    category_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ContactCategory:
    return _get_category_or_404(category_id, db)


@app.put("/categories/{category_id}", response_model=ContactCategoryRead)
def update_category(
    category_id: int,
    payload: ContactCategoryUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ContactCategory:
    category = _get_category_or_404(category_id, db)
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(category, key, value)
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category title already exists") from exc
    db.refresh(category)
    return category


@app.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    category = _get_category_or_404(category_id, db)
    db.delete(category)
    db.commit()


# ======================
# Contacts
# ======================
def _get_contact_or_404(contact_id: int, db: Session) -> Contact:
    contact = db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return contact


@app.post("/contacts", response_model=ContactRead, status_code=status.HTTP_201_CREATED)
def create_contact(
    payload: ContactCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Contact:
    contact_data = payload.model_dump()
    if contact_data.get("created_by") is None:
        contact_data["created_by"] = current_user.id
    contact = Contact(**contact_data)
    db.add(contact)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Contact email already exists") from exc
    db.refresh(contact)
    return contact


@app.get("/contacts", response_model=List[ContactRead])
def list_contacts(
    category_id: Optional[int] = Query(None, description="Filter contacts by category"),
    created_by: Optional[int] = Query(None, description="Filter contacts by creator"),
    search: Optional[str] = Query(None, description="Search by name or email"),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> List[Contact]:
    query = db.query(Contact)
    if category_id is not None:
        query = query.filter(Contact.category_id == category_id)
    if created_by is not None:
        query = query.filter(Contact.created_by == created_by)
    if search:
        like_expr = f"%{search}%"
        query = query.filter((Contact.name.ilike(like_expr)) | (Contact.email.ilike(like_expr)))
    return query.order_by(Contact.created_at.desc()).all()


@app.get("/contacts/{contact_id}", response_model=ContactRead)
def get_contact(
    contact_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Contact:
    return _get_contact_or_404(contact_id, db)


@app.put("/contacts/{contact_id}", response_model=ContactRead)
def update_contact(
    contact_id: int,
    payload: ContactUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Contact:
    contact = _get_contact_or_404(contact_id, db)
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(contact, key, value)
    db.add(contact)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Contact email already exists") from exc
    db.refresh(contact)
    return contact


@app.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(
    contact_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    contact = _get_contact_or_404(contact_id, db)
    db.delete(contact)
    db.commit()


# ======================
# History
# ======================
def _validate_task_status(status_value: Optional[str]) -> Optional[str]:
    if status_value is None:
        return None
    allowed = {choice for choice in TaskStatus.enums}
    if status_value not in allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid task status value")
    return status_value


def _get_history_or_404(history_id: int, db: Session) -> History:
    history = db.get(History, history_id)
    if not history:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="History entry not found")
    return history


@app.post("/history", response_model=HistoryRead, status_code=status.HTTP_201_CREATED)
def create_history(
    payload: HistoryCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> History:
    _validate_task_status(payload.status)
    history_data = payload.model_dump()
    if history_data.get("user_id") is None:
        history_data["user_id"] = current_user.id
    history = History(**history_data)
    db.add(history)
    db.commit()
    db.refresh(history)
    return history


@app.get("/history", response_model=List[HistoryRead])
def list_history(
    contact_id: Optional[int] = Query(None, description="Filter by contact"),
    user_id: Optional[int] = Query(None, description="Filter by user"),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> List[History]:
    if status_filter:
        _validate_task_status(status_filter)
    query = db.query(History)
    if contact_id is not None:
        query = query.filter(History.contact_id == contact_id)
    if user_id is not None:
        query = query.filter(History.user_id == user_id)
    if status_filter:
        query = query.filter(History.status == status_filter)
    return query.order_by(History.occurred_at.desc()).all()


@app.get("/history/{history_id}", response_model=HistoryRead)
def get_history(
    history_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> History:
    return _get_history_or_404(history_id, db)


@app.put("/history/{history_id}", response_model=HistoryRead)
def update_history(
    history_id: int,
    payload: HistoryCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> History:
    history = _get_history_or_404(history_id, db)
    _validate_task_status(payload.status)
    for key, value in payload.model_dump().items():
        setattr(history, key, value)
    db.add(history)
    db.commit()
    db.refresh(history)
    return history


@app.delete("/history/{history_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_history(
    history_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    history = _get_history_or_404(history_id, db)
    db.delete(history)
    db.commit()


# ======================
# Settings
# ======================
def _get_settings(db: Session) -> Optional[Settings]:
    return db.query(Settings).order_by(Settings.id.asc()).first()


@app.get("/settings", response_model=SettingsRead)
def read_settings(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Settings:
    settings = _get_settings(db)
    if not settings:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Settings not initialized")
    return settings


@app.put("/settings", response_model=SettingsRead)
def update_settings(
    payload: SettingsUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Settings:
    settings = _get_settings(db)
    if not settings:
        settings = Settings(api_url=str(payload.api_url))
        db.add(settings)
    else:
        settings.api_url = str(payload.api_url)
        db.add(settings)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Settings constraint violation") from exc
    db.refresh(settings)
    return settings