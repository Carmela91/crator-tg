# CRATOR-TG Architecture

## Mapping from CRATOR Multiseeds

| Multiseeds | CRATOR-TG |
|------------|-----------|
| `TorHandler` | `TelegramHandler` (Telethon) |
| `Crawler` BFS | `TelegramCollector` BFS |
| `extract_internal_links` | `EntityExtractor` |
| `Downloader` | rate-limited Telethon calls |
| `CrawlerMonitor` | `GraphMonitor` |
| `FileSaver` HTML | `MessageSaver` JSONL |
| `nodes.csv` / `edges.csv` | same + type/weight/temporal |

## Pipeline B flow

1. Load seeds (`@channel` / `t.me/...`)
2. Connect Telethon session
3. BFS queue: (channel, depth, parent)
4. For each channel (if public):
   - resolve entity + metadata
   - fetch N recent messages
   - extract mentions, forwards, URLs, onions, wallets
   - add weighted edges; enqueue new channels if depth allows
5. Export graph + stop monitor

## Graph model

**Nodes:** channel, url, onion, wallet, forward_ref  
**Edges:** mention, forward, shares_url, posts_onion, shares_wallet  
**Weights:** occurrence counters  
**Temporal:** first_seen / last_seen on nodes and edges
