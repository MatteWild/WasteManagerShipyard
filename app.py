import streamlit as st
import pandas as pd
from io import BytesIO
from datetime import date
import logging
from html import escape

from database import (
    get_client,
    get_profile,
    load_ships,
    load_records,
    save_record,
    save_ship,
)

# =====================================================
# CONFIGURAZIONE
# =====================================================

st.set_page_config(
    page_title="WasteManager Shipyard",
    page_icon="♻️",
    layout="wide"
)


st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background: #f1f5f9;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stSidebar"] {background: #102338; color: #eef5ff;}
[data-testid="stSidebar"] :is(p,h1,h2,h3,label,span) {color: #eef5ff;}
[data-testid="stSidebar"] button {background: #193550; border-color: #537087;}
[data-testid="stSidebar"] button:hover {background: #244564;}
[data-testid="stSidebar"] [role="radiogroup"] label {padding: .4rem .1rem;}
.block-container {max-width: 90rem; padding-top: 3.8rem; padding-bottom: 3rem;}
[data-testid="stMainBlockContainer"] :is(h1,h2,h3) {color: #102338; letter-spacing: -.025em;}
[data-testid="stMainBlockContainer"] {color: #17314a;}
[data-testid="stMainBlockContainer"] label p {color: #17314a;}
[data-testid="stMetric"], [data-testid="stForm"] {
    background: #fff; padding: 1.15rem; border: 1px solid #d5e0eb; border-radius: .85rem;
}
[data-testid="stMetric"] :is(p,[data-testid="stMetricValue"]) {color: #163650;}
[data-testid="stMainBlockContainer"] button[kind="primary"],
[data-testid="stMainBlockContainer"] button[kind="primaryFormSubmit"] {
    background: #087c72; border-color: #087c72; color: #fff;
}
.wm-hero {background: linear-gradient(115deg,#102338,#164e59); color: #fff;
    border-radius: 1rem; padding: clamp(1.25rem,4vw,2.4rem); margin-bottom: 1.2rem;}
[data-testid="stMainBlockContainer"] .wm-hero h1 {
    color: #fff; font-size: clamp(1.7rem,4vw,2.7rem); margin: 0; padding: 0;
}
.wm-hero p {color: #d7e9f1; margin: .55rem 0 0;}
@media (max-width: 640px) {.block-container {padding-top: 3rem;}}
</style>
""", unsafe_allow_html=True)


def page_header(title, description):
    st.markdown(
        f'<section class="wm-hero"><h1>{escape(title)}</h1><p>{escape(description)}</p></section>',
        unsafe_allow_html=True,
    )


REGISTER_COLUMNS = {
    "record_date": "Data",
    "ship_name": "Nave",
    "job_number": "Commessa",
    "cer_code": "Codice CER",
    "waste_description": "Descrizione rifiuto",
    "quantity": "Quantità",
    "unit": "Unità",
    "waste_type": "Tipo",
    "storage_area": "Area di deposito",
    "destination": "Destinazione",
    "notes": "Note",
}


def show_records(frame, columns=None):
    if columns is None:
        columns = REGISTER_COLUMNS
    display = frame.reindex(columns=columns).rename(columns=REGISTER_COLUMNS)
    display["Data"] = pd.to_datetime(display["Data"], errors="coerce").dt.strftime("%d/%m/%Y")
    st.dataframe(display, use_container_width=True, hide_index=True)


# Inizializzazione sessione
if "user" not in st.session_state:
    st.session_state["user"] = None

if "profile" not in st.session_state:
    st.session_state["profile"] = None

if "client" not in st.session_state:
    st.session_state["client"] = None


# =====================================================
# FUNZIONI
# =====================================================

def logout():
    try:
        if st.session_state["client"]:
            st.session_state["client"].auth.sign_out()
    except Exception:
        pass

    st.session_state["user"] = None
    st.session_state["profile"] = None
    st.session_state["client"] = None
    st.session_state.pop("flash", None)
    st.session_state.pop("nav_page", None)

    st.rerun()


def login():
    page_header("WasteManager Shipyard", "Accedi al registro rifiuti delle commesse navali.")

    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        submitted = st.form_submit_button(
            "Accedi",
            type="primary",
            use_container_width=True
        )

    if submitted:

        if not email or not password:
            st.error("Inserisci email e password.")
            return

        try:
            client = get_client()

            response = client.auth.sign_in_with_password({
                "email": email.strip(),
                "password": password
            })

            user = response.user

            if user is None:
                st.error("Accesso non riuscito.")
                return

            profile = get_profile(client, user.id)

            if not profile:
                st.error(
                    "Utente autenticato, ma profilo non trovato. "
                    "Contatta l'amministratore."
                )
                return

            role = str(profile.get("role", "")).lower().strip()

            if role not in ["admin", "hse", "consultazione"]:
                st.error("Profilo utente non autorizzato.")
                return

            st.session_state["client"] = client
            st.session_state["user"] = user
            st.session_state["profile"] = profile

            st.rerun()

        except Exception as e:
            st.error("Errore durante l'accesso.")
            logging.getLogger(__name__).error("Operazione non riuscita (%s)", type(e).__name__)


def check_login():

    if st.session_state.get("user") is None:
        return False

    if st.session_state.get("profile") is None:
        return False

    return True


def get_role():
    profile = st.session_state.get("profile") or {}
    return str(profile.get("role", "")).lower().strip()


def export_excel(data):

    df = pd.DataFrame(data)

    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(
            writer,
            index=False,
            sheet_name="Registro Rifiuti"
        )

    return output.getvalue()


# =====================================================
# CONTROLLO ACCESSO
# =====================================================

if not check_login():
    login()
    st.stop()


# =====================================================
# UTENTE E PROFILO
# =====================================================

client = st.session_state["client"]
profile = st.session_state["profile"]

role = get_role()

nome_utente = profile.get("full_name") or "Utente"


# =====================================================
# MENU LATERALE
# =====================================================

st.sidebar.title("WasteManager")
st.sidebar.caption("Shipyard · Gestione rifiuti")

st.sidebar.write("---")

st.sidebar.text(nome_utente)
st.sidebar.write(f"**Profilo:** {role.upper()}")

st.sidebar.write("---")

menu = [
    "Dashboard",
    "Registro Rifiuti",
]

if role in ["admin", "hse"]:
    menu.append("Nuova Registrazione")

if role == "admin":
    menu.append("Gestione Commesse")

pagina = st.sidebar.radio(
    "Navigazione",
    menu,
    key="nav_page"
)

st.sidebar.write("---")

if st.sidebar.button("Esci", use_container_width=True):
    logout()


# =====================================================
# CARICAMENTO DATI
# =====================================================

try:
    ships = load_ships(client)
    records = load_records(client)

except Exception as e:
    st.error("Errore nel caricamento dei dati.")
    logging.getLogger(__name__).error("Caricamento non riuscito (%s)", type(e).__name__)
    st.stop()


# =====================================================
# DASHBOARD
# =====================================================

if message := st.session_state.pop("flash", None):
    st.success(message)

if pagina == "Dashboard":
    page_header("Dashboard rifiuti", "Indicatori e ultimi movimenti delle commesse navali.")
    frame = pd.DataFrame(records)
    commesse, movimenti, codici = st.columns(3)
    commesse.metric("Commesse / navi", len(ships))
    movimenti.metric("Registrazioni", len(frame))
    codici.metric("Codici CER registrati", frame["cer_code"].nunique() if records else 0)

    if frame.empty:
        st.info("Non sono ancora presenti registrazioni.")
    else:
        st.subheader("Quantità per codice CER")
        unit = st.selectbox("Unità di misura", sorted(frame["unit"].dropna().unique()))
        selected = frame.loc[frame["unit"].eq(unit)].copy()
        selected["quantity"] = pd.to_numeric(selected["quantity"], errors="coerce")
        totals = selected.groupby("cer_code")["quantity"].sum(min_count=1).dropna()
        total_label = f"{totals.sum():,.3f}".translate(str.maketrans(",.", ".,"))
        st.metric(f"Quantità totale ({unit})", total_label)
        st.bar_chart(
            totals.nlargest(10).rename(f"Quantità ({unit})"),
            color="#087c72",
        )
        st.caption("Fino a 10 codici CER per quantità, nell’unità selezionata.")
        st.subheader("Ultime registrazioni")
        show_records(frame.head(8), tuple(REGISTER_COLUMNS)[:7])

elif pagina == "Registro Rifiuti":
    page_header("Registro rifiuti", "Consulta i movimenti e scarica il registro filtrato in Excel.")
    frame = pd.DataFrame(records)
    if frame.empty:
        st.info("Non sono ancora presenti registrazioni.")
    else:
        ship_col, cer_col, search_col = st.columns([1.2, 1, 1.5])
        ship_labels = {
            ship["id"]: f'{ship["name"]} · {ship["job_number"]}' for ship in ships
        }
        ship_id = ship_col.selectbox(
            "Nave / commessa", [None, *frame["ship_id"].dropna().unique()],
            format_func=lambda value: "Tutte" if value is None else ship_labels.get(value, str(value)),
        )
        cer = cer_col.selectbox(
            "Codice CER", [None, *sorted(frame["cer_code"].dropna().unique())],
            format_func=lambda value: "Tutti" if value is None else value,
        )
        query = search_col.text_input("Cerca nella descrizione").strip()
        if ship_id is not None:
            frame = frame.loc[frame["ship_id"].eq(ship_id)]
        if cer is not None:
            frame = frame.loc[frame["cer_code"].eq(cer)]
        if query:
            frame = frame.loc[frame["waste_description"].str.contains(query, case=False, regex=False, na=False)]

        if frame.empty:
            st.info("Nessuna registrazione corrisponde ai filtri.")
        else:
            st.caption(f"Registrazioni visualizzate · {len(frame)}")
            show_records(frame)
            st.download_button(
                label="Scarica Excel",
                data=export_excel(frame.to_dict("records")),
                file_name="Registro_Rifiuti.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )


# =====================================================
# NUOVA REGISTRAZIONE
# =====================================================

elif pagina == "Nuova Registrazione":

    page_header("Nuova registrazione", "Registra un movimento associandolo alla nave e alla commessa.")

    if role not in ["admin", "hse"]:
        st.error("Non hai i permessi necessari.")
        st.stop()

    if not ships:

        st.warning(
            "Non ci sono commesse disponibili. "
            "Contatta l'amministratore."
        )

    else:

        with st.form("nuovo_rifiuto", clear_on_submit=False):

            details, timing = st.columns([2, 1])

            elenco_navi = {
                f"{s['name']} - {s.get('job_number', '')}": s["id"]
                for s in ships
            }

            nave = details.selectbox(
                "Nave / Commessa",
                list(elenco_navi.keys())
            )

            data_registrazione = timing.date_input(
                "Data registrazione",
                value=date.today(),
                format="DD/MM/YYYY"
            )

            cer = st.text_input(
                "Codice CER",
                placeholder="Es. 150110*"
            )

            descrizione = st.text_input(
                "Descrizione rifiuto"
            )

            amount, measure = st.columns([2, 1])
            quantita = amount.number_input(
                "Quantità",
                min_value=0.0,
                step=0.1,
                format="%.3f"
            )

            unita = measure.selectbox(
                "Unità di misura",
                ["kg", "ton", "litri", "mc", "pezzi"]
            )

            destinazione = st.text_input(
                "Destinazione / Impianto"
            )

            note = st.text_area("Note")

            salva = st.form_submit_button(
                "Salva registrazione",
                type="primary",
                use_container_width=True
            )

        if salva:

            if not cer.strip() or not descrizione.strip():
                st.error(
                    "Inserisci il codice CER e la descrizione."
                )

            elif quantita <= 0:
                st.error("La quantità deve essere maggiore di zero.")

            else:

                payload = {
                    "ship_id": elenco_navi[nave],
                    "record_date": str(data_registrazione),
                    "cer_code": cer.strip(),
                    "waste_description": descrizione.strip(),
                    "quantity": float(quantita),
                    "unit": unita,
                    "destination": destinazione.strip(),
                    "notes": note.strip(),
                    "created_by": st.session_state["user"].id
                }

                try:

                    save_record(client, payload)

                    st.session_state["flash"] = "Registrazione salvata."

                    st.rerun()

                except Exception as e:

                    st.error("Errore durante il salvataggio.")
                    logging.getLogger(__name__).error("Operazione non riuscita (%s)", type(e).__name__)


# =====================================================
# GESTIONE COMMESSE
# =====================================================

elif pagina == "Gestione Commesse":

    page_header("Gestione commesse", "Consulta le navi in anagrafica e crea una nuova commessa.")

    if role != "admin":
        st.error("Accesso riservato agli amministratori.")
        st.stop()

    if ships:
        names = {"name": "Nave", "job_number": "Commessa", "description": "Note"}
        st.dataframe(pd.DataFrame(ships).reindex(columns=names).rename(columns=names),
                     hide_index=True, use_container_width=True)
    st.subheader("Nuova commessa")

    with st.form("nuova_commessa"):

        ship_col, job_col = st.columns([2, 1])
        nome_nave = ship_col.text_input("Nome nave")

        numero_commessa = job_col.text_input(
            "Numero commessa"
        )

        descrizione_nave = st.text_area(
            "Descrizione / Note"
        )

        salva_nave = st.form_submit_button(
            "Crea commessa",
            type="primary",
            use_container_width=True
        )

    if salva_nave:

        if not nome_nave.strip() or not numero_commessa.strip():

            st.error(
                "Inserisci il nome della nave "
                "e il numero della commessa."
            )

        else:

            try:

                save_ship(client, {
                    "name": nome_nave.strip(),
                    "job_number": numero_commessa.strip(),
                    "description": descrizione_nave.strip()
                })

                st.session_state["flash"] = "Commessa creata."

                st.rerun()

            except Exception as e:

                st.error("Errore nella creazione della commessa.")
                logging.getLogger(__name__).error("Operazione non riuscita (%s)", type(e).__name__)


# =====================================================
# PIEDE PAGINA
# =====================================================

st.sidebar.caption("WasteManager Shipyard")
st.sidebar.caption("Gestione ambientale commesse navali")
