import os
import streamlit as st
from supabase import create_client


def get_client():
    """Connette l'app a Supabase usando le credenziali configurate nei Secrets."""
    from streamlit.errors import StreamlitSecretNotFoundError

    try:
        secrets = st.secrets.to_dict()
    except StreamlitSecretNotFoundError:
        secrets = {}
    url = secrets.get("SUPABASE_URL") or os.getenv("SUPABASE_URL")
    key = secrets.get("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_ANON_KEY")

    if not url or not key:
        raise RuntimeError(
            "Credenziali Supabase mancanti. Configura SUPABASE_URL e "
            "SUPABASE_ANON_KEY nei Secrets di Streamlit."
        )
    return create_client(url, key)


def get_profile(client, user_id):
    response = (
        client.table("profiles")
        .select("id, full_name, role")
        .eq("id", user_id)
        .single()
        .execute()
    )
    return response.data


def load_ships(client):
    response = (
        client.table("ships")
        .select("*")
        .order("name")
        .execute()
    )
    return response.data or []


def load_records(client):
    records = []
    last_id = None
    while True:
        query = client.table("waste_records").select("*, ships(name, job_number)")
        if last_id is not None:
            query = query.lt("id", last_id)
        page = query.order("id", desc=True).limit(500).execute().data or []
        if not page:
            break
        records.extend(page)
        last_id = page[-1]["id"]

    rows = []
    for original in records:
        row = dict(original)
        ship = row.pop("ships", None) or {}
        row["ship_name"] = ship.get("name", "")
        row["job_number"] = ship.get("job_number", "")
        rows.append(row)
    return sorted(rows, key=lambda row: (row["record_date"], row["id"]), reverse=True)


def load_cer_codes(client):
    return client.table("cer_codes").select("code, description").order("code").execute().data or []


def save_cer_code(client, code, description):
    payload = {"code": code, "description": description}
    return client.table("cer_codes").upsert(payload, on_conflict="code").execute()


def save_record(client, payload):
    return client.table("waste_records").insert(payload).execute()


def update_record(client, record_id, payload):
    return (
        client.table("waste_records")
        .update(payload)
        .eq("id", record_id)
        .execute()
    )


def delete_record(client, record_id):
    return (
        client.table("waste_records")
        .delete()
        .eq("id", record_id)
        .execute()
    )


def save_ship(client, payload):
    return client.table("ships").insert(payload).execute()
