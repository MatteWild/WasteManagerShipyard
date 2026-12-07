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
    response = (
        client.table("waste_records")
        .select("*, ships(name, job_number)")
        .order("record_date", desc=True)
        .execute()
    )

    rows = []
    for original in response.data or []:
        row = dict(original)
        ship = row.pop("ships", None) or {}
        row["ship_name"] = ship.get("name", "")
        row["job_number"] = ship.get("job_number", "")
        rows.append(row)
    return rows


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
