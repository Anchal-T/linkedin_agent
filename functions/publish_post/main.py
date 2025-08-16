import os
import json
from datetime import datetime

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

    post_id = body.get("postId")
    user_id = body.get("userId") or (getattr(context.req, 'headers', {}) or {}).get("x-appwrite-user-id")

    if not post_id or not user_id:
        return context.res.json({"error": "Missing postId or userId"}, 400)

    db = _ensure_db()

    database_id = _get_env("APPWRITE_DATABASE_ID")
    posts_col = _get_env("APPWRITE_COLLECTION_CONTENT_POSTS")

    # TODO: Integrate LinkedIn API. For now, mark as posted and timestamp.
    updated = db.update_document(
        database_id,
        posts_col,
        post_id,
        {
            "status": "posted",
            "posted_at": datetime.utcnow().isoformat() + "Z",
        },
    )

    return context.res.json({
        "postId": updated["$id"],
        "status": updated.get("status", "posted"),
        "posted_at": updated.get("posted_at"),
    })
