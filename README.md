# WasteManager Shipyard

Applicazione Streamlit per la gestione dei rifiuti di più navi/commesse di cantiere.

## File inclusi

- `app.py`: interfaccia dell'applicazione (usa il codice app.py già fornito in chat).
- `database.py`: collegamento a Supabase e funzioni di lettura/scrittura.
- `requirements.txt`: librerie Python necessarie.
- `supabase_schema.sql`: tabelle e regole di accesso del database.

## Ruoli

- `admin`: gestione completa, comprese navi/commesse e cancellazione.
- `hse`: consultazione di tutte le navi e inserimento/modifica delle registrazioni rifiuti.
- `consultazione`: sola lettura di dashboard, registrazioni e report.

## 1. Creare il database Supabase

1. Crea un progetto su Supabase.
2. Apri **SQL Editor**.
3. Incolla ed esegui tutto il contenuto di `supabase_schema.sql`.
4. Da **Authentication > Users**, crea il primo utente.
5. Copia l'UUID dell'utente e inserisci il profilo nel SQL Editor, sostituendo i valori:

```sql
insert into public.profiles (id, full_name, role)
values ('UUID-UTENTE-SUPABASE', 'Nome Amministratore', 'admin');
```

Per gli altri utenti, crea prima l'account in Authentication e poi il relativo profilo con ruolo `hse` oppure `consultazione`.

## 2. Preparare i file

Metti nella stessa cartella:
- `app.py` (il codice principale già ricevuto in chat)
- `database.py`
- `requirements.txt`

## 3. Avvio in locale

Apri il terminale nella cartella del progetto e installa le dipendenze:

```bash
pip install -r requirements.txt
```

Crea la cartella `.streamlit` e il file `.streamlit/secrets.toml` con:

```toml
SUPABASE_URL = "https://TUO-PROGETTO.supabase.co"
SUPABASE_ANON_KEY = "LA-TUA-CHIAVE-ANON"
```

Avvia:

```bash
streamlit run app.py
```

Non inserire mai la `service_role` key nel codice, in GitHub o nei Secrets dell'app. Usa la chiave anon/publishable e lascia che le policy RLS del database applichino i permessi.

## 4. Pubblicazione online

1. Carica i file del progetto su un repository GitHub privato o pubblico.
2. Su Streamlit Community Cloud crea una nuova app collegando il repository e selezionando `app.py`.
3. Nella sezione **Secrets** dell'app inserisci le due variabili `SUPABASE_URL` e `SUPABASE_ANON_KEY` nel formato TOML mostrato sopra.
4. Avvia il deploy.

## Nota

Questo è lo scheletro tecnico iniziale. Prima dell'uso operativo, verifica il codice `app.py` insieme allo schema SQL: i nomi dei campi usati dall'interfaccia devono corrispondere a quelli delle tabelle. Esegui prove con un account per ciascun ruolo e verifica che le policy RLS impediscano davvero le operazioni non autorizzate.
