# CRATOR-TG Daily Development Log

## 13/12/2026

### Implemented
- Created repository folder `crator-tg/`
- Defined initial architecture aligned with CRATOR Multiseeds
- Implemented **Pipeline B** (Live Telegram Discovery) scaffold:
  - `TelegramHandler` (Telethon, public_only, FloodWait)
  - `TelegramCollector` multi-seed BFS
  - `EntityExtractor` (mentions, t.me, forward, url, onion, wallet)
  - `GraphBuilder` + `GraphMonitor` + exporter (CSV/JSON/GEXF/GraphML)
  - `MessageSaver` JSONL
  - `seed_bridge` from Multiseeds dumps
  - Orchestrator `crator_tg.py`
- Config: `resources/crator_tg.yml`, `.env.example`, `seeds.txt`
- Stubs: Pipeline A, Pipeline C, analysis/

### Problems
- Telegram rate limits / FloodWait (handled with sleep + limiter)
- First-run interactive auth required for Telethon session

### Future ideas
- Pipeline A dataset ingestion into same graph layer
- Temporal communities
- Bot detection layer
- Threat / influence scores (RQ2–RQ3)
- Pipeline C definition

---

## 13/12/2026 (sera) — operational bootstrap

### Implemented
- `MockTelegramHandler` + `--dry-run` end-to-end offline Pipeline B
- `setup_check.py` / `crator_tg.py --check`
- `crator_tg_smoke.yml` (limiti ridotti)
- `--bridge-scan` su dump Multiseeds → `seeds_bridged.txt`
- Prima dry-run riuscita: **4 canali, 11 nodi, 14 archi**
  - output: `data/crator-tg-smoke-20261213-171852/`

### Problems
- Nessun `resources/.env` (API Telegram) → live bloccata finché non configurato
- `crator-multiseed/data` vuota in locale → bridge non trova seed t.me reali
- Seed list live ancora commentata

### Next
1. Copiare `.env.example` → `.env` con API_ID/HASH
2. Login Telethon interattivo
3. Seed pubblici reali in `seeds.txt`
4. Prima run LIVE smoke

---

## 13/12/2026 — dataset seed extraction

### Implemented
- `extractors/dataset_seed_extractor.py`
- CLI: `python crator_tg.py --extract-seeds <dataset> --min-count 2 --copy-to-seeds`
- Run on `Desktop/multiseeds-dataset` (5158 txt):
  - 584 file con hit Telegram
  - 28 seed unici (min_count=1)
  - seed “quality” min_count≥2 scritti in `resources/seeds.txt`
- Output: `seeds_from_dataset.txt/.csv/.json`

### Note
- Subset pubblico esclude file onion-bearing → densità TG più bassa del dataset completo
- Se esiste dump full (con onion), rilanciare extractor sullo stesso path

### Auth account ricerca
- Preferire SIM fisica prepaid dedicata alla ricerca (più affidabile di virtual SIM)
- Molte SIM virtuali/VOIP sono bloccate da Telegram in verifica

---

## 13/12/2026 — clean_dataset.zip (normalizzato)

### Dataset
- Path: `Desktop/clean_dataset.zip` (~101 MB, 7241 HTML)
- Categorie file: `hacking_*` (6983), `droga_*` (258)
- Supporto ZIP aggiunto all'extractor + `fast_zip_seed_extract.py`

### Risultato estrazione (min_count≥2, solo t.me)
- hit files con t.me: migliaia
- **21 seed unici** → `resources/seeds_from_clean_dataset.txt/.csv/.json`
- Top: `@dwfteam` (3866), `@professordeal`, `@dwf4ever`, …

### Merge
- `seeds.txt` = multiseeds-dataset ∪ clean_dataset (dedup)

---

## 13/12/2026 — darkweb_research.db (grezzo SQLite)

### Dataset
- Path: `Desktop/darkweb_research.db` (~1.6 MB)
- Tables: `rooms` (8 market/forum), `products` (25028)
- Colonne products: id, room_id, title, price
- Rooms: Nexus, Abacus, Thorium, Tor2door, Tradia, TagForum, ForumDark, Forum4

### Estrazione TG
- hit rows con t.me/@ : 38
- **4 seed** (2 nuovi vs merge precedente)
  - `@rudolf250` (17, ForumDark)
  - `@all_portal` (11, ForumDark) — già in clean_dataset
  - `@taichicanaa` (8, ForumDark) — nuovo
  - `@everythinglegit12` (2, ForumDark) — nuovo
- Output: `seeds_from_darkweb_db.txt/.csv/.json`
- `seeds.txt` merged → **33 seed**

### Nota
- DB = catalogo prodotti (title/price), non HTML full-page → densità Telegram bassa
- Utile come grezzo strutturato market; per più seed TG serve HTML/messaggi completi

---

## 13/12/2026 — raw dirs `da stampare/dataset` + `Nexus`

### Dataset
- `dataset/`: Abacus, Forum4, TagForum, Thorium, Tradia, cocorico-market, forum (~15.8k HTML, ~4 GB)
- `Nexus/`: pages+graph+monitor (1011 file, CRATOR crawl style)

### Estrazione t.me
| Folder | files | t.me hits | note |
|--------|------:|----------:|------|
| Abacus | 451 | 0 | done |
| Forum4 | 306 | 0 | done |
| TagForum | 199 | 0 | done |
| forum | 17 | 0 | done |
| Nexus | 1011 | 0 | done |
| Thorium / Tradia / cocorico | large | n/a | OneDrive I/O too slow; skipped full pass |

### Finding
- "telegram" appare quasi solo nelle **regole market** (divieto contatto off-platform)
- **Nessun canale t.me** nei raw market/Nexus scansionati
- Seed TG restano da clean_dataset + multiseeds + db → **seeds.txt = 33**

### Output
- `seeds_from_raw_dirs.txt/.json` (meta, 0 seed)
