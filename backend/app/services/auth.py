from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password, create_access_token
from app.models.ops import User


# Authentication settings
MAX_FAILED_ATTEMPTS = 5
LOCK_DURATION_MINUTES = 15


# Domain exceptions
class EmailAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class AccountLocked(Exception):
    pass


def register_user(
    db: Session,
    email: str,
    password: str,
    consent_training: bool = False,
) -> User:
    """Register a new user."""

    normalized_email = email.strip().lower()

    existing_user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    if existing_user:
        raise EmailAlreadyRegistered()

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        consent_training=consent_training,
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Handles concurrent registration with the same email.
        raise EmailAlreadyRegistered()

    db.refresh(user)

    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> tuple[User, str]:
    """Authenticate a user and generate an access token."""

    normalized_email = email.strip().lower()
    now = datetime.now(timezone.utc)

    # Lock the row to prevent concurrent login attempts from
    # overwriting the failed-attempt counter.
    user = db.scalar(
        select(User)
        .where(User.email == normalized_email)
        .with_for_update()
    )

    if not user:
        raise InvalidCredentials()

    # Check whether the account is temporarily locked.
    if user.locked_until is not None:
        if user.locked_until > now:
            raise AccountLocked()

        # The previous lock has expired.
        user.failed_attempts = 0
        user.locked_until = None

    # Verify password.
    if not verify_password(password, user.password_hash):
        user.failed_attempts += 1

        if user.failed_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = now + timedelta(
                minutes=LOCK_DURATION_MINUTES
            )

        db.commit()

        if user.locked_until is not None:
            raise AccountLocked()

        raise InvalidCredentials()

    # Successful authentication resets failed attempts.
    user.failed_attempts = 0
    user.locked_until = None

    db.commit()
    db.refresh(user)

    # Generate JWT using the user's UUID as subject.
    access_token = create_access_token(str(user.user_id))

    return user, access_token