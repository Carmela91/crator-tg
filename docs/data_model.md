# Data Model

## Channel node

| Attribute | Description |
|-----------|-------------|
| id | `@username` (lower) |
| channel_id | Telegram numeric id |
| username | public username |
| title | channel title |
| description | about text |
| subscribers | participants_count |
| depth | BFS depth from seed |
| is_seed | bool |
| first_seen / last_seen | unix timestamps |

## Edge

| Attribute | Description |
|-----------|-------------|
| source / target | node ids |
| type | mention \| forward \| shares_url \| posts_onion \| shares_wallet |
| weight | occurrence count |
| first_seen / last_seen | unix timestamps |

## Message (raw JSONL)

| Field | Description |
|-------|-------------|
| channel | seed key |
| msg_id | Telegram message id |
| date | ISO/str timestamp |
| text | message body |
| views / forwards | counters if present |
| fwd_from | forward metadata |
