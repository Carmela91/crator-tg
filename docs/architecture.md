# CRATOR-TG Architecture

CRATOR-TG adapts the CRATOR Multiseeds multi-seed crawler DNA to **public Telegram** ecosystems via Telethon.

```
Seed sources (Multiseeds dumps / HTML ZIP / SQLite / analyst list)
        │
        ▼
  extractors (dataset / zip / db / bridge) → resources/seeds.txt
        │
        ▼
╔═══════════════════════ PIPELINE B (v1) ═══════════════════════╗
║  TelegramHandler (Telethon, public_only, FloodWait)           ║
║            │                                                  ║
║  TelegramCollector — BFS multi-seed                           ║
║    depth · max_channels · max_messages · max_time             ║
║            │                                                  ║
║  EntityExtractor                                              ║
║    @mentions · t.me · forwards · URL · onion · wallets        ║
║            │                                                  ║
║  GraphBuilder (multilayer, weighted, temporal)                ║
╚══════════════════════════╤════════════════════════════════════╝
                           │
         ┌─────────────────┼─────────────────┐
         ▼                 ▼                 ▼
   MessageSaver       GraphMonitor        Exporter
   messages/*.jsonl   monitor/*.csv   CSV·JSON·GEXF·GraphML
                           │
                           ▼
                    data/<run>/
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         Pipeline A   Community/Threat  Pipeline C
         (dataset)        (v2)           (TBD)
```

## Mapping from CRATOR Multiseeds

| Multiseeds | CRATOR-TG |
|------------|-----------|
| `TorHandler` | `TelegramHandler` (Telethon) |
| `Crawler` BFS | `TelegramCollector` BFS |
| `extract_internal_links` | `EntityExtractor` |
| `Downloader` | rate-limited Telethon calls |
| `CrawlerMonitor` | `GraphMonitor` |
| `FileSaver` HTML | `MessageSaver` JSONL |
| `nodes.csv` / `edges.csv` | same + type / weight / temporal |

## Pipeline B flow

1. Load seeds (`@channel` / `t.me/...`)
2. Connect Telethon session
3. BFS queue: `(channel, depth, parent)`
4. For each channel (if public):
   - resolve entity + metadata
   - fetch N recent messages
   - extract mentions, forwards, URLs, onions, wallets
   - add weighted edges; enqueue new channels if depth allows
5. Export graph + stop monitor

## Graph model

**Nodes:** `channel`, `url`, `onion`, `wallet`, `forward_ref`  
**Edges:** `mention`, `forward`, `shares_url`, `posts_onion`, `shares_wallet`  
**Weights:** occurrence counters  
**Temporal:** `first_seen` / `last_seen` on nodes and edges

## Ethics defaults

- `public_only: true`
- Hard bounds: depth, max_channels, max_messages, max_time
- FloodWait-aware rate limiting
- Credentials / sessions / investigation seed lists not committed
