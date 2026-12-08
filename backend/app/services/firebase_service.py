"""Firebase Authentication & Firestore persistence adapter with graceful local fallback."""

from __future__ import annotations

import hmac
import logging
from typing import Any, Dict, Optional

from fastapi import Header, HTTPException, WebSocket, status

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class FirebaseService:
    """Provides Firebase Auth verification and Firestore operational sync."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._app = None
        self._db = None
        self._auth = None
        self._local_mirror: Dict[str, Dict[str, Any]] = {}

        if self.settings.has_firebase_config:
            try:
                import firebase_admin  # type: ignore
                from firebase_admin import auth, credentials, firestore  # type: ignore

                if not firebase_admin._apps:
                    cred = credentials.Certificate(self.settings.firebase_credentials_path)
                    self._app = firebase_admin.initialize_app(
                        cred, {"projectId": self.settings.firebase_project_id}
                    )
                else:
                    self._app = firebase_admin.get_app()
                self._db = firestore.client(app=self._app)
                self._auth = auth
                logger.info("Firebase Admin SDK initialized for project %s", self.settings.firebase_project_id)
            except Exception as exc:
                logger.warning("Firebase Admin unavailable, using local mirror: %s", exc)
                self._db = None
                self._auth = None

    @property
    def is_live(self) -> bool:
        return self._db is not None

    def persist_operation(self, collection: str, doc_id: str, data: Dict[str, Any]) -> str:
        """Persist document to Firestore or local simulated store."""
        self._local_mirror.setdefault(collection, {})[doc_id] = data
        if self._db is not None:
            try:
                self._db.collection(collection).document(doc_id).set(data, merge=True)
                return "firestore"
            except Exception as exc:
                logger.warning("Firestore write failed, kept in local mirror: %s", exc)
        return "local-simulated"

    def verify_bearer_token(self, authorization: Optional[str]) -> Dict[str, Any]:
        """Verify Firebase ID token or local demo operator token when REQUIRE_AUTH is enabled."""
        if not self.settings.require_auth:
            return {"uid": "demo-operator", "email": "commander@resqswarm.local", "mode": "demo"}

        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid Bearer authorization header",
            )

        token = authorization.split(" ", 1)[1].strip()
        if self._auth is not None:
            try:
                decoded = self._auth.verify_id_token(token)
                return {"uid": decoded.get("uid"), "email": decoded.get("email"), "mode": "firebase"}
            except Exception as exc:
                logger.warning("Firebase ID token verification failed: %s", exc)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid Firebase ID token",
                ) from exc

        if hmac.compare_digest(token, self.settings.operator_api_secret):
            return {"uid": "local-operator", "email": "operator@resqswarm.local", "mode": "local-secret"}

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid operator credentials",
        )


    def verify_websocket_auth(self, websocket: WebSocket) -> Dict[str, Any]:
        """Verify WebSocket credentials when REQUIRE_AUTH is enabled."""
        if not self.settings.require_auth:
            return {"uid": "demo-operator", "email": "commander@resqswarm.local", "mode": "demo"}
        auth_header = websocket.headers.get("authorization")
        if not auth_header:
            token = (websocket.query_params.get("token") or "").strip()
            if token:
                auth_header = f"Bearer {token}"
        return self.verify_bearer_token(auth_header)


firebase_service = FirebaseService()


def require_operator(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    """FastAPI dependency protecting sensitive dispatch/approval endpoints."""
    return firebase_service.verify_bearer_token(authorization)
