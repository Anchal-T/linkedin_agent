import os
import json
from appwrite.client import Client
from appwrite.services.databases import Databases
from appwrite.services.databases import Databases
from appwrite.services.databases import Databases
from dotenv import load_dotenv

load_dotenv()

endpoint = os.environ.get("APPWRITE_ENDPOINT", "")
project_id = os.environ.get("APPWRITE_PROJECT_ID", "")
api_key = os.environ.get("APPWRITE_API_KEY", "")

# IDs (fill from your project)
database_id = os.environ.get("APPWRITE_DATABASE_ID", "")
col_profiles = os.environ.get("APPWRITE_COLLECTION_USER_PROFILES", "")
col_posts = os.environ.get("APPWRITE_COLLECTION_CONTENT_POSTS", "")
col_perf = os.environ.get("APPWRITE_COLLECTION_PERFORMANCE", "")

COLLECTIONS = {
    col_profiles: {
        "user_id": {"type": "string", "required": True},
        "work_history": {"type": "string"},
        "skills": {"type": "array", "elements": "string"},
        "interests": {"type": "array", "elements": "string"},
        "brand_voice_preferences": {"type": "string"},
    },
    col_posts: {
        "user_id": {"type": "string", "required": True},
        "post_type": {"type": "string"},
        "content_body": {"type": "string"},
        "hashtags": {"type": "array", "elements": "string"},
        "status": {"type": "string"},
        "scheduled_at": {"type": "datetime"},
        "posted_at": {"type": "datetime"},
        "linkedin_post_urn": {"type": "string"},
        "created_at": {"type": "string"},
    },
    col_perf: {
        "post_id": {"type": "string"},
        "likes_count": {"type": "integer"},
        "comments_count": {"type": "integer"},
        "shares_count": {"type": "integer"},
        "reach": {"type": "integer"},
        "fetched_at": {"type": "datetime"},
    },
}


def make_client():
    if not (endpoint and project_id and api_key):
        raise SystemExit("Missing APPWRITE config for setup script")
    client = Client()
    client.set_endpoint(endpoint)
    client.set_project(project_id)
    client.set_key(api_key)
    return client


def ensure_collections():
    from appwrite.services.databases import Databases
    from appwrite.exception import AppwriteException

    client = make_client()
    db = Databases(client)

    # Ensure database exists (script assumes already created)
    # Create collections and attributes if missing
    for col_id, attrs in COLLECTIONS.items():
        if not col_id:
            print("WARN: Collection ID missing, skip")
            continue
        try:
            db.get_collection(database_id, col_id)
            print(f"Collection exists: {col_id}")
        except Exception:
            print(f"Creating collection: {col_id}")
            db.create_collection(database_id, collection_id=col_id, name=col_id, permissions=[])
        # Attributes
        try:
            existing = db.list_attributes(database_id, col_id)
            existing_names = {a.get("key") or a.get("$id") for a in existing.get("attributes", [])}
        except Exception:
            existing_names = set()
        for name, spec in attrs.items():
            if name in existing_names:
                continue
            t = spec.get("type")
            try:
                if t == "string":
                    db.create_string_attribute(database_id, col_id, key=name, size=1000, required=spec.get("required", False))
                elif t == "integer":
                    db.create_integer_attribute(database_id, col_id, key=name, required=spec.get("required", False))
                elif t == "datetime":
                    db.create_datetime_attribute(database_id, col_id, key=name, required=spec.get("required", False))
                elif t == "array" and spec.get("elements") == "string":
                    db.create_string_attribute(database_id, col_id, key=name, size=1000, required=False, array=True)
                else:
                    print(f"Skip unsupported type for {name}: {t}")
            except Exception as e:
                print(f"Attr create failed for {name}: {e}")


if __name__ == "__main__":
    ensure_collections()
    print("Setup complete.")
