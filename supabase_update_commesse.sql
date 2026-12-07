-- Eseguire una volta nel SQL Editor del progetto Supabase esistente.
-- Per un progetto nuovo, eseguire prima supabase_schema.sql originale.
begin;

alter table public.waste_records
    add column if not exists trip_ref text,
    add column if not exists volume_m3 numeric(15,3) check (volume_m3 >= 0);

-- Voci iniziali di uso frequente. L'amministratore può estendere il catalogo dall'app.
-- Riferimento: https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32014D0955
insert into public.cer_codes (code, description) values
    ('150101', 'Imballaggi di carta e cartone'),
    ('150102', 'Imballaggi in plastica'),
    ('150103', 'Imballaggi in legno'),
    ('150104', 'Imballaggi metallici'),
    ('150106', 'Imballaggi in materiali misti'),
    ('150110*', 'Imballaggi con residui di sostanze pericolose o da esse contaminati'),
    ('150202*', 'Assorbenti, filtri, stracci e indumenti protettivi contaminati da sostanze pericolose'),
    ('150203', 'Assorbenti, filtri, stracci e indumenti protettivi diversi da quelli della voce 15 02 02*'),
    ('170201', 'Legno'),
    ('170202', 'Vetro'),
    ('170203', 'Plastica'),
    ('170401', 'Rame, bronzo e ottone'),
    ('170402', 'Alluminio'),
    ('170403', 'Piombo'),
    ('170405', 'Ferro e acciaio'),
    ('170407', 'Metalli misti'),
    ('170801*', 'Materiali edili a base di gesso contaminati da sostanze pericolose'),
    ('170802', 'Materiali edili a base di gesso diversi da quelli della voce 17 08 01*'),
    ('190801', 'Residui di vagliatura'),
    ('190401', 'Rifiuti vetrificati'),
    ('200101', 'Carta e cartone'),
    ('200102', 'Vetro'),
    ('200108', 'Rifiuti biodegradabili di cucine e mense'),
    ('200301', 'Rifiuti urbani non differenziati'),
    ('200307', 'Rifiuti ingombranti')
on conflict (code) do nothing;

commit;

