# CRATOR-TG

**Telegram Intelligence & Multi-Seed Community Discovery**

Research framework for ethical mapping of **public** Telegram ecosystems  
starting from one or more seed channels, with multilayer graph construction  
and export for community / threat analysis.

Sister project of **CRATOR Multiseeds** (Tor/onion multi-seed crawler):  
same DNA — **seed → BFS expansion → entity extraction → weighted graph → export**.

> Academic / defensive OSINT only. Collects **public** channels  
> (`public_only: true`). No private chats, no invite bypass.

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │              CRATOR-TG                  │
                    │   Telegram Intelligence Framework       │
                    └─────────────────────────────────────────┘

   Seed sources
   ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐
   │ Multiseeds / │  │ Offline HTML │  │ Analyst seeds /  │
   │ Tor dumps    │  │ ZIP / SQLite │  │ seeds.txt        │
   └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘
          │                 │                    │
          └────────────┬────┴────────────────────┘
                       ▼
              extractors (dataset / zip / db / bridge)
                       │
                       ▼
                 resources/seeds.txt
                       │
        ╔══════════════╧══════════════╗
        ║     PIPELINE B (v1 LIVE)    ║
        ╚══════════════╤══════════════╝
                       ▼
              TelegramHandler (Telethon)
                 public_only + rate limit + FloodWait
                       │
                       ▼
              TelegramCollector (BFS multi-seed)
                 depth / max_channels / max_messages / max_time
                       │
                       ▼
              EntityExtractor
                 @mentions · t.me · forwards · URL · onion · wallets
                       │
                       ▼
              GraphBuilder (multilayer, weighted, temporal)
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
     MessageSaver   GraphMonitor   Exporter
     messages.jsonl  CSV monitor   CSV·JSON·GEXF·GraphML
                       │
                       ▼
              data/<run>/  →  Unified Graph Layer
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
   Pipeline A      Community       Pipeline C
   (dataset stub)  / Threat (v2)   (TBD stub)
```

### Mapping from CRATOR Multiseeds

| Multiseeds (Tor)         | CRATOR-TG (Telegram)         |
|--------------------------|------------------------------|
| `TorHandler`             | `TelegramHandler` (Telethon) |
| `Crawler` BFS            | `TelegramCollector` BFS      |
| `extract_internal_links` | `EntityExtractor`            |
| `Downloader`             | rate-limited API calls       |
| `CrawlerMonitor`         | `GraphMonitor`               |
| `FileSaver` (HTML)       | `MessageSaver` (JSONL)       |
| `nodes.csv` / `edges.csv`| same + type/weight/temporal  |

### Pipelines

| Pipeline | Role | Status |
|----------|------|--------|
| **B** Live Telethon multi-seed | Core contribution | **v1 implemented** |
| **A** Offline dataset → graph | Multiseeds/HTML reuse | Stub + seed extractors |
| **C** Secondary / Tor↔TG merge | TBD | Stub |
| Analysis | Community + threat score | Phase 2 |

### Research questions

- **RQ1** Auto community discovery from multi-seed public channels?
- **RQ2** Which relations (mention, forward, URL/onion/wallet) drive structure?
- **RQ3** Multilayer community risk scoring?

---

## Quick start

```bash
git clone https://github.com/Carmela91/crator-tg.git
cd crator-tg
pip install -r requirements.txt
cd python

# Environment check
python setup_check.py

# Offline end-to-end (no API keys) — mock multi-seed graph
python crator_tg.py --dry-run

# Live (public channels only)
# 1) copy resources/.env.example → resources/.env
# 2) set TG_API_ID / TG_API_HASH from https://my.telegram.org
# 3) copy resources/seeds.example.txt → resources/seeds.txt
python crator_tg.py --config ../resources/crator_tg_smoke.yml
```

First live run: interactive Telethon login (phone + code).  
Sessions stay in `resources/sessions/` (gitignored).

### Extract seeds from offline dumps

```bash
python crator_tg.py --extract-seeds "D:\\path\\to\\dataset" --min-count 2 --copy-to-seeds
python extractors/fast_zip_seed_extract.py "D:\\clean_dataset.zip" ../resources 2
python extractors/extract_db_seeds.py "D:\\darkweb_research.db" ../resources 1
```

---

## Repository layout

```
crator-tg/
├── README.md
├── requirements.txt
├── .gitignore
├── docs/
│   ├── architecture.md
│   ├── data_model.md
│   └── daily_log.md
├── resources/
│   ├── crator_tg.yml
│   ├── crator_tg_smoke.yml
│   ├── seeds.example.txt
│   └── .env.example
└── python/
    ├── crator_tg.py
    ├── setup_check.py
    ├── collector/      # Telethon, BFS, mock, rate limit
    ├── extractors/     # entities, bridge, dataset/zip/db
    ├── graph/          # builder, monitor, exporter
    ├── pipelines/      # B live · A stub · C stub
    ├── storage/
    ├── analysis/       # phase 2
    └── tests/
```

---

## Graph model (v1)

**Nodes:** `channel`, `url`, `onion`, `wallet`, `forward_ref`  
**Edges:** `mention`, `forward`, `shares_url`, `posts_onion`, `shares_wallet`  
**Weights:** occurrence counters · **Temporal:** `first_seen` / `last_seen`

### Run output

```
data/<project>-<timestamp>/
  messages/*.jsonl
  graph/nodes.csv edges.csv graph.json graph.gexf graph.graphml
  monitor/collected.csv scheduled.csv skipped.csv
```

---

## Configuration

| Key | Meaning |
|-----|---------|
| `collector.depth` | BFS hop limit |
| `collector.max_channels` | hard cap on channels |
| `collector.max_messages_per_channel` | messages per channel |
| `collector.max_time` | wall-clock seconds |
| `collector.public_only` | skip private entities |
| `collector.wait_request` | delay between API calls |

---

## Ethics & safety

- Public channels only by default  
- Bounds on depth, channels, messages, time  
- FloodWait-aware rate limiting  
- Credentials/sessions never committed  
- Investigation seed lists stay local (gitignored); only `seeds.example.txt` is published  
- For academic research and defensive threat intelligence  

---

## Related

- CRATOR Multiseeds: [github.com/Carmela91/crator-multiseed](https://github.com/Carmela91/crator-multiseed)

## License / citation

Research prototype. Cite CRATOR-TG architecture and the Multiseeds line of work when used in publications.

