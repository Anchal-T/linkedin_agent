import os
import json

try:
    from appwrite.client import Client
    from appwrite.services.databases import Databases
except Exception:
    Client = None
    Databases = None


def _get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _ensure_db():
    client = Client()
    endpoint = _get_env("APPWRITE_ENDPOINT")
    project_id = _get_env("APPWRITE_PROJECT_ID")
    key = _get_env("APPWRITE_FUNCTION_API_KEY") or _get_env("APPWRITE_API_KEY")

    if not (endpoint and project_id and key):
        raise RuntimeError("Missing Appwrite config: endpoint/project/key.")

    client.set_endpoint(endpoint)
    client.set_project(project_id)
    client.set_key(key)
    db = Databases(client)
    return db


def main(context):
    # Accept profile data and upsert a profile document for the current user.
    body = {}
    try:
        body = getattr(context.req, 'body_json', None) or {}
    except Exception:
        pass
    if not body:
        try:
            raw = getattr(context.req, 'body_text', None) or ''
            if raw:
                body = json.loads(raw)
        except Exception:
            body = {}

    headers = getattr(context.req, 'headers', {}) or {}
    user_id = body.get("userId") or headers.get("x-appwrite-user-id")

    if not user_id:
        return context.res.json({"error": "Missing userId"}, 400)

    work_history = body.get("work_history", "")
    skills = body.get("skills", [])
    interests = body.get("interests", [])
    brand_voice = body.get("brand_voice_preferences", "")

    db = _ensure_db()

    database_id = _get_env("APPWRITE_DATABASE_ID")
    profiles_col = _get_env("APPWRITE_COLLECTION_USER_PROFILES")

    # Try to upsert by creating with fixed ID = user_id, else update
    try:
        doc = db.create_document(
            database_id,
            profiles_col,
            document_id=user_id,
            data={
                "user_id": user_id,
                "work_history": work_history,
                "skills": skills,
                "interests": interests,
                "brand_voice_preferences": brand_voice,
            },
        )
    except Exception:
        doc = db.update_document(
            database_id,
            profiles_col,
            user_id,
            {
                "work_history": work_history,
                "skills": skills,
                "interests": interests,
                "brand_voice_preferences": brand_voice,
            },
        )

    return context.res.json({
        "profileId": doc["$id"],
        "ok": True,
    })
