import streamlit as st
import pandas as pd
from io import BytesIO
from datetime import date

from database import (
    get_client,
    get_profile,
    load_ships,
    load_records,
    save_record,
)

# =====================================================
# CONFIGURAZIONE
# =====================================================

st.set_page_config(
    page_title="WasteManager Shipyard",
    page_icon="♻️",
    layout="wide"
)

ROLE_ADMIN = "admin"
ROLE_HSE = "hse"
ROLE_VIEW = "consultazione"

EDIT_ROLES = {ROLE_ADMIN, ROLE_HSE}


# =====================================================
# FUNZIONI
# =====================================================

def logout():
    for key in [
        "supabase",
        "access_token",
        "refresh_token",
        "user",
        "profile"
    ]:
        st.session_state.pop(key, None)

    st.rerun()


def get_role():
    profile = st.session_state.get("profile") or {}
    return profile.get("role", ROLE_VIEW)


def crea_excel(df):

    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(
            writer,
            sheet_name="Registro Rifiuti",
            index=False
        )

    return output.getvalue()


# =====================================================
# LOGIN
# =====================================================

def login():

    st.title("♻️ WASTEMANAGER SHIPYARD")

    st.subheader("Accesso al gestionale")

    st.write("Gestione ambientale delle commesse navali")

    with st.form("login_form"):

        email = st.text_input("Email aziendale")

        password = st.text_input(
            "Password",
            type="password"
        )

        entra = st.form_submit_button(
            "ACCEDI",
            use_container_width=True
        )

    if entra:

        if not email or not password:

            st.warning("Inserire email e password")

            return

        try:

            client = get_client()

            auth = client.auth.sign_in_with_password({
                "email": email,
                "password": password
            })

            client.postgrest.auth(
                auth.session.access_token
            )

            st.session_state.supabase = client

            st.session_state.access_token = (
                auth.session.access_token
            )

            st.session_state.refresh_token = (
                auth.session.refresh_token
            )

            st.session_state.user = auth.user

            st.session_state.profile = get_profile(
                client,
                auth.user.id
            )

            st.rerun()

        except Exception:

            st.error(
                "Accesso non riuscito. "
                "Controllare le credenziali."
            )


if "supabase" not in st.session_state:

    login()

    st.stop()


# =====================================================
# AUTENTICAZIONE
# =====================================================

client = st.session_state.supabase

client.postgrest.auth(
    st.session_state.access_token
)

user = st.session_state.user

profile = st.session_state.profile

role = get_role()

nome_utente = (
    profile.get("full_name")
    or user.email
)


if role not in [
    ROLE_ADMIN,
    ROLE_HSE,
    ROLE_VIEW
]:

    st.error("Profilo utente non autorizzato")

    st.stop()


# =====================================================
# MENU LATERALE
# =====================================================

with st.sidebar:

    st.title("♻️ WASTEMANAGER")

    st.write("SHIPYARD MANAGEMENT")

    st.divider()

    st.write("Utente:", nome_utente)

    st.write("Profilo:", role.upper())

    st.divider()

    menu = [
        "Dashboard",
        "Registro Rifiuti"
    ]

    if role in EDIT_ROLES:

        menu.append("Nuova Registrazione")

    if role == ROLE_ADMIN:

        menu.append("Gestione Navi")

    pagina = st.radio(
        "NAVIGAZIONE",
        menu
    )

    st.divider()

    st.button(
        "ESCI",
        on_click=logout,
        use_container_width=True
    )


# =====================================================
# CARICAMENTO DATABASE
# =====================================================

st.title("♻️ WASTEMANAGER SHIPYARD")

st.caption(
    "Sistema di gestione e monitoraggio rifiuti navali"
)

try:

    ships = load_ships(client)

    records = load_records(client)

except Exception as errore:

    st.error("Errore di collegamento al database")

    st.code(str(errore))

    st.stop()


df = pd.DataFrame(records)


# =====================================================
# DASHBOARD
# =====================================================

if pagina == "Dashboard":

    st.header("DASHBOARD GENERALE")

    if df.empty:

        st.info("Nessuna registrazione presente")

    else:

        df["quantity"] = pd.to_numeric(
            df["quantity"],
            errors="coerce"
        ).fillna(0)

        totale_registrazioni = len(df)

        navi = df["ship_id"].nunique()

        pericolosi = int(
            (df["hazardous"] == True).sum()
        )

        non_pericolosi = int(
            (df["hazardous"] == False).sum()
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "REGISTRAZIONI",
            totale_registrazioni
        )

        c2.metric(
            "COMMESSE",
            navi
        )

        c3.metric(
            "RIFIUTI PERICOLOSI",
            pericolosi
        )

        c4.metric(
            "RIFIUTI NON PERICOLOSI",
            non_pericolosi
        )

        st.divider()

        st.subheader("Quantità per unità di misura")

        quantita = (
            df.groupby("unit")["quantity"]
            .sum()
        )

        st.dataframe(
            quantita,
            use_container_width=True
        )

        col1, col2 = st.columns(2)

        with col1:

            st.subheader("Registrazioni per nave")

            grafico_navi = df.groupby(
                "ship_name"
            ).size()

            st.bar_chart(grafico_navi)

        with col2:

            st.subheader("Registrazioni per CER")

            grafico_cer = df.groupby(
                "cer_code"
            ).size()

            st.bar_chart(grafico_cer)

        st.divider()

        st.subheader("Ultime registrazioni")

        st.dataframe(
            df.sort_values(
                "record_date",
                ascending=False
            ).head(15),
            use_container_width=True
        )


# =====================================================
# REGISTRO RIFIUTI
# =====================================================

elif pagina == "Registro Rifiuti":

    st.header("REGISTRO RIFIUTI")

    if df.empty:

        st.info("Nessun rifiuto registrato")

    else:

        col1, col2, col3 = st.columns(3)

        navi = ["Tutte"] + sorted(
            df["ship_name"].dropna().unique().tolist()
        )

        cer = ["Tutti"] + sorted(
            df["cer_code"].dropna().unique().tolist()
        )

        with col1:

            filtro_nave = st.selectbox(
                "Filtra per nave",
                navi
            )

        with col2:

            filtro_cer = st.selectbox(
                "Filtra per CER",
                cer
            )

        with col3:

            filtro_pericolosita = st.selectbox(
                "Pericolosità",
                [
                    "Tutte",
                    "Pericolosi",
                    "Non pericolosi"
                ]
            )

        ricerca = st.text_input(
            "Ricerca libera"
        )

        if filtro_nave != "Tutte":

            df = df[
                df["ship_name"] == filtro_nave
            ]

        if filtro_cer != "Tutti":

            df = df[
                df["cer_code"] == filtro_cer
            ]

        if filtro_pericolosita == "Pericolosi":

            df = df[df["hazardous"] == True]

        elif filtro_pericolosita == "Non pericolosi":

            df = df[df["hazardous"] == False]

        if ricerca:

            mask = df.astype(str).apply(
                lambda x: x.str.contains(
                    ricerca,
                    case=False,
                    na=False
                )
            ).any(axis=1)

            df = df[mask]

        st.write(
            "Registrazioni trovate:",
            len(df)
        )

        st.dataframe(
            df,
            use_container_width=True
        )

        st.download_button(
            "📥 SCARICA REPORT EXCEL",
            data=crea_excel(df),
            file_name="WasteManager_Report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )


# =====================================================
# NUOVA REGISTRAZIONE
# =====================================================

elif pagina == "Nuova Registrazione":

    st.header("NUOVA REGISTRAZIONE RIFIUTI")

    if role not in EDIT_ROLES:

        st.error("Non autorizzato")

        st.stop()

    navi_attive = [
        nave for nave in ships
        if nave.get("active", True)
    ]

    opzioni_navi = {
        f'{n["name"]} - {n["job_number"]}': n["id"]
        for n in navi_attive
    }

    if not opzioni_navi:

        st.warning("Nessuna nave attiva presente")

        st.stop()

    with st.form("nuovo_rifiuto"):

        nave = st.selectbox(
            "Nave / Commessa",
            list(opzioni_navi)
        )

        col1, col2 = st.columns(2)

        with col1:

            data = st.date_input(
                "Data registrazione",
                value=date.today()
            )

            codice_cer = st.text_input(
                "Codice CER"
            )

            descrizione = st.text_input(
                "Descrizione rifiuto"
            )

            pericolosita = st.selectbox(
                "Pericolosità",
                [
                    "Non pericoloso",
                    "Pericoloso"
                ]
            )

        with col2:

            quantita = st.number_input(
                "Quantità",
                min_value=0.0,
                step=0.1
            )

            unita = st.selectbox(
                "Unità di misura",
                ["kg", "t", "m³", "nr"]
            )

            ditta = st.text_input(
                "Ditta produttrice"
            )

            destinazione = st.selectbox(
                "Destinazione",
                [
                    "Da definire",
                    "Recupero",
                    "Smaltimento"
                ]
            )

        note = st.text_area("Note")

        salva = st.form_submit_button(
            "💾 REGISTRA RIFIUTO",
            use_container_width=True
        )

    if salva:

        if not codice_cer or not descrizione:

            st.error(
                "Inserire codice CER e descrizione"
            )

        elif quantita <= 0:

            st.error(
                "La quantità deve essere maggiore di zero"
            )

        else:

            try:

                save_record(client, {

                    "ship_id": opzioni_navi[nave],

                    "record_date": data.isoformat(),

                    "cer_code": codice_cer,

                    "description": descrizione,

                    "hazardous": (
                        pericolosita == "Pericoloso"
                    ),

                    "quantity": quantita,

                    "unit": unita,

                    "producer": ditta,

                    "destination_type": destinazione,

                    "notes": note,

                    "created_by": user.id

                })

                st.success(
                    "Rifiuto registrato correttamente"
                )

                st.rerun()

            except Exception as errore:

                st.error(
                    f"Errore durante il salvataggio: {errore}"
                )


# =====================================================
# GESTIONE NAVI
# =====================================================

elif pagina == "Gestione Navi":

    st.header("GESTIONE COMMESSE / NAVI")

    if role != ROLE_ADMIN:

        st.error(
            "Sezione riservata all'amministratore"
        )

        st.stop()

    st.subheader("Inserimento nuova nave")

    with st.form("nuova_nave"):

        nome_nave = st.text_input(
            "Nome nave"
        )

        commessa = st.text_input(
            "Numero commessa"
        )

        cantiere = st.text_input(
            "Cantiere"
        )

        data_inizio = st.date_input(
            "Data inizio attività",
            value=date.today()
        )

        inserisci = st.form_submit_button(
            "AGGIUNGI NAVE"
        )

    if inserisci:

        if not nome_nave or not commessa:

            st.error(
                "Nome nave e numero commessa obbligatori"
            )

        else:

            try:

                client.table("ships").insert({

                    "name": nome_nave,

                    "job_number": commessa,

                    "yard": cantiere,

                    "start_date": data_inizio.isoformat(),

                    "active": True

                }).execute()

                st.success(
                    "Nave inserita correttamente"
                )

                st.rerun()

            except Exception as errore:

                st.error(
                    f"Errore: {errore}"
                )

    st.divider()

    st.subheader("Elenco commesse")

    st.dataframe(
        pd.DataFrame(ships),
        use_container_width=True
    )