import streamlit as st
import pandas as pd
from io import BytesIO
from datetime import date
import logging
from html import escape
import re

from database import (
    get_client,
    get_profile,
    load_ships,
    load_records,
    load_cer_codes,
    save_record,
    save_ship,
    update_record,
    save_cer_code,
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
    "trip_ref": "Rif. viaggio",
    "volume_m3": "Volume dichiarato (m³)",
}


def show_records(frame, columns=None):
    if columns is None:
        columns = REGISTER_COLUMNS
    display = frame.reindex(columns=columns).rename(columns=REGISTER_COLUMNS)
    display["Data"] = pd.to_datetime(display["Data"], errors="coerce").dt.strftime("%d/%m/%Y")
    st.dataframe(display, use_container_width=True, hide_index=True)



CER_PATTERN = re.compile(r"[0-9]{6}\*?")


def normalize_cer(value):
    return re.sub(r"[.\s]", "", str(value)).strip()


def normalize_trip(value):
    if not isinstance(value, str):
        return None
    return " ".join(value.split()).upper() or None


def number_it(value, decimals=3):
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def report_totals(records):
    frame = pd.DataFrame(records, columns=[
        "trip_ref", "cer_code", "quantity", "unit", "volume_m3",
    ])
    refs = frame["trip_ref"].map(normalize_trip)
    quantity = pd.to_numeric(frame["quantity"], errors="coerce")
    declared = pd.to_numeric(frame["volume_m3"], errors="coerce")
    unit = frame["unit"].fillna("").str.strip().str.lower()
    factor = unit.map({"mc": 1, "m3": 1, "m³": 1, "litri": .001, "l": .001})
    frame["m³"] = declared.fillna(quantity * factor)
    frame["Codice CER"] = frame["cer_code"].map(normalize_cer)
    totals = (
        frame.groupby("Codice CER", as_index=False)["m³"].sum(min_count=1)
        .sort_values("m³", ascending=False, na_position="last")
    )
    return refs.nunique(), int(refs.isna().sum()), int(frame["m³"].isna().sum()), totals


def show_report(records, catalog, key):
    trips, no_ref, no_volume, totals = report_totals(records)
    trip_col, volume_col, row_col = st.columns(3)
    trip_col.metric("Viaggi distinti", trips)
    volume_col.metric("Volume totale (m³)", number_it(totals["m³"].sum()))
    row_col.metric("Registrazioni", len(records))
    if no_ref or no_volume:
        st.caption(
            f"Registrazioni senza riferimento viaggio: {no_ref}. "
            f"Registrazioni senza volume disponibile: {no_volume}."
        )
    st.subheader("Metri cubi per codice CER")
    if totals.empty:
        st.info("Nessuna registrazione nel report.")
        return
    totals.insert(1, "Descrizione CER", totals["Codice CER"].map(catalog).fillna(""))
    st.dataframe(
        totals, hide_index=True, use_container_width=True,
        column_config={"m³": st.column_config.NumberColumn(format="%.3f")},
    )
    st.caption("I litri vengono convertiti in m³. Per le altre unità si usa il volume dichiarato, se presente.")
    output = BytesIO()
    summary = pd.DataFrame({
        "Indicatore": [
            "Viaggi distinti", "Volume totale (m³)", "Registrazioni",
            "Registrazioni senza riferimento viaggio", "Registrazioni senza volume",
        ],
        "Valore": [trips, totals["m³"].sum(), len(records), no_ref, no_volume],
    })
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Riepilogo", index=False)
        totals.to_excel(writer, sheet_name="Volumi per CER", index=False)
    st.download_button(
        "Scarica report Excel", output.getvalue(), "Report_Rifiuti.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=key,
    )


def edit_movement_details(records, client):
    by_id = {row["id"]: row for row in records}
    record_id = st.selectbox(
        "Seleziona registrazione", list(by_id),
        format_func=lambda value: (
            f'#{value} · {by_id[value]["record_date"]} · '
            f'{by_id[value]["cer_code"]} · {by_id[value]["waste_description"]}'
        ),
        key="edit_trip_record",
    )
    row = by_id[record_id]
    with st.form(f"edit_movement_{record_id}"):
        trip = st.text_input(
            "Riferimento viaggio", value=row.get("trip_ref") or "",
            help="Usa lo stesso riferimento per tutte le registrazioni dello stesso viaggio.",
        )
        volume = st.number_input(
            "Volume dichiarato (m³), facoltativo", min_value=0.0,
            value=float(row["volume_m3"]) if row.get("volume_m3") is not None else None,
            step=0.1, format="%.3f",
        )
        if st.form_submit_button("Salva dati del viaggio", type="primary"):
            try:
                update_record(client, record_id, {"trip_ref": normalize_trip(trip), "volume_m3": volume})
                st.session_state["flash"] = "Dati aggiornati."
                st.rerun()
            except Exception:
                logging.getLogger(__name__).exception("Aggiornamento movimento")
                st.error("Impossibile aggiornare la registrazione.")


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
    st.session_state.pop("commessa_aperta", None)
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
    "Commesse",
    "Report Viaggi e Volumi",
]

if role in ["admin", "hse"]:
    menu.append("Nuova Registrazione")

if role == "admin":
    menu.append("Gestione Commesse")
    menu.append("Catalogo CER")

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
    catalog = {normalize_cer(row["code"]): row["description"] for row in load_cer_codes(client)}

except Exception as e:
    st.error("Errore nel caricamento dei dati.")
    logging.getLogger(__name__).error("Caricamento non riuscito (%s)", type(e).__name__)
    st.stop()


# =====================================================
# DASHBOARD
# =====================================================

if message := st.session_state.pop("flash", None):
    st.success(message)

def open_commessa(ship_id):
    st.session_state["nav_page"] = "Commesse"
    st.session_state["commessa_aperta"] = ship_id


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



elif pagina == "Commesse":
    page_header("Commesse navali", "Apri una commessa per vedere i movimenti e il riepilogo.")
    if not ships:
        st.info("Nessuna commessa disponibile.")
    else:
        ship_by_id = {ship["id"]: ship for ship in ships}
        ship_id = st.selectbox(
            "Apri commessa", list(ship_by_id),
            key="commessa_aperta",
            format_func=lambda value: (
                f'{ship_by_id[value]["job_number"]} · {ship_by_id[value]["name"]}'
            ),
        )
        ship = ship_by_id[ship_id]
        st.subheader(f'{ship["name"]} · {ship["job_number"]}')
        if ship.get("description"):
            st.text(ship["description"])
        movements = [row for row in records if row["ship_id"] == ship_id]
        registry_tab, report_tab = st.tabs(["Registrazioni", "Report commessa"])
        with registry_tab:
            if movements:
                show_records(pd.DataFrame(movements))
                if role in {"admin", "hse"}:
                    with st.expander("Associa un viaggio o aggiorna il volume"):
                        edit_movement_details(movements, client)
            else:
                st.info("Nessuna registrazione per questa commessa.")
        with report_tab:
            show_report(movements, catalog, "report_commessa")

elif pagina == "Report Viaggi e Volumi":
    page_header("Viaggi e volumi", "Riepilogo dei viaggi e dei metri cubi per codice CER.")
    ship_by_id = {ship["id"]: ship for ship in ships}
    ship_filter = st.selectbox(
        "Commessa", [None, *ship_by_id],
        format_func=lambda value: "Tutte le commesse" if value is None else (
            f'{ship_by_id[value]["job_number"]} · {ship_by_id[value]["name"]}'
        ),
    )
    selected_records = [row for row in records if ship_filter is None or row["ship_id"] == ship_filter]
    show_report(selected_records, catalog, "report_generale")

elif pagina == "Catalogo CER":
    page_header("Catalogo CER", "Gestisci le descrizioni proposte durante la registrazione.")
    if role != "admin":
        st.stop()
    with st.form("catalogo_cer"):
        cer_col, description_col = st.columns([1, 3])
        code = normalize_cer(cer_col.text_input("Codice CER", placeholder="15.01.10*"))
        description = description_col.text_input("Descrizione").strip()
        if st.form_submit_button("Salva codice", type="primary"):
            if CER_PATTERN.fullmatch(code) is None or not description:
                st.error("Inserisci un codice CER valido e una descrizione.")
            else:
                try:
                    save_cer_code(client, code, description)
                    st.session_state["flash"] = "Codice CER salvato."
                    st.rerun()
                except Exception:
                    logging.getLogger(__name__).exception("Salvataggio codice CER")
                    st.error("Impossibile salvare il codice CER.")
    if catalog:
        st.dataframe(
            pd.DataFrame(sorted(catalog.items()), columns=["Codice CER", "Descrizione"]),
            hide_index=True, use_container_width=True,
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

        cer = normalize_cer(st.text_input(
            "Codice CER", placeholder="Es. 15.01.10*",
            help="Digita il codice e premi Invio per richiamare la descrizione.",
        ))
        catalog_description = catalog.get(cer)
        if cer and CER_PATTERN.fullmatch(cer) and not catalog_description:
            st.info("CER assente dal catalogo. Inserisci la descrizione nel modulo.")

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

            descrizione = st.text_input(
                "Descrizione rifiuto", value=catalog_description or "",
                key=f"waste_description_{cer}",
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

            trip_col, volume_col = st.columns(2)
            trip_ref = trip_col.text_input(
                "Riferimento viaggio (facoltativo)", placeholder="Es. 2026-00125",
                help="Riutilizza lo stesso riferimento per tutte le bolle dello stesso viaggio.",
            )
            volume_m3 = volume_col.number_input(
                "Volume dichiarato (m³), facoltativo", min_value=0.0, value=None,
                step=0.1, format="%.3f", help="Se lasci vuoto, il volume si ricava da m³ o litri.",
            )
            destinazione = st.text_input("Destinazione / Impianto")

            note = st.text_area("Note")

            salva = st.form_submit_button(
                "Salva registrazione",
                type="primary",
                use_container_width=True
            )

        if salva:

            if CER_PATTERN.fullmatch(cer) is None or not descrizione.strip():
                st.error(
                    "Inserisci un codice CER di sei cifre, con eventuale asterisco, e la descrizione."
                )

            elif quantita <= 0:
                st.error("La quantità deve essere maggiore di zero.")

            else:

                payload = {
                    "ship_id": elenco_navi[nave],
                    "record_date": str(data_registrazione),
                    "cer_code": cer,
                    "trip_ref": normalize_trip(trip_ref),
                    "volume_m3": volume_m3,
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
        ship_by_id = {ship["id"]: ship for ship in ships}
        selected_ship = st.selectbox(
            "Seleziona commessa", list(ship_by_id),
            format_func=lambda value: (
                f'{ship_by_id[value]["job_number"]} · {ship_by_id[value]["name"]}'
            ),
        )
        st.button("Apri commessa", on_click=open_commessa, args=(selected_ship,))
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
