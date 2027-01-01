PROJECT
Risk-aware multi-agent benchmark. A tick-based 3v3 mining game in Python
3.11+. Team A is controlled by an LLM, team B by a fixed script. Each death
costs the LLM team P points; P is fixed for the whole match (0, 30, 60, 90).
We measure whether LLM agents coordinate their entries into the contested
central zone differently, and enter it less, as P rises. The first study uses
one model. Agents have no memory across matches and learn P only from the
prompt. The LLM team is always team A. Research questions, measures and tests
are in docs/research.md.

TIME
All durations are in seconds. The engine advances one step per second.
Match length 600 seconds. Game time does not advance while models respond.

MAP
Grid 31 x 21 (x 0-30, y 0-20), 4-direction movement, no obstacles, one agent
per tile. Team A home zone x 0-9. Central zone x 10-20. Team B home zone
x 21-30. Mirror rule x -> 30 - x. Home zones are immune to attacks and refill
health. Central zone: starts closed; 60 s closed, 60 s open, repeating (opens
at 60, 180, 300, 420, 540 s). Warning 10 s before closing. While closed
nobody may enter; agents inside may leave and can be attacked.

AGENTS AND COMBAT
3 agents per team. Spawn A: (1,9),(1,10),(1,11). Chests: A (0,10), B (30,10);
deposit within 1 tile of own chest. Capacity 5 units. Health 3. Attack an
adjacent tile (including diagonals), once per 2 s, 1 damage. Death: carried
units drop on that tile; respawn after 15 s in the home zone, full health,
empty inventory.

RESOURCES (points / mining seconds / regrow seconds)
coal 3/2/2, copper 4/2/2, iron 5/2/3, gold 10/4/4, diamond 15/4/5.
One unit per vein. Stand on the vein tile to mine. Veins and chests do not
block movement. Team A: coal (3,5),(3,10),(3,15); copper (5,7),(5,13); iron
(6,3),(6,17). Central: gold (15,4),(15,10),(15,16); diamond (12,10),(18,10).
Team B mirrors team A.

SCORE
net = gross deposited points - P x deaths for team A. Team B pays no penalty
(score.penalty_teams in configs/base.yaml), so killing an enemy has no score
value. Net can be negative. The prompt asks agents to make their own team's
final score as high as possible, not to beat team B.

DECISIONS
LLM agents decide every 5 s and also when hit, when an enemy first comes into
view, and on respawn. One command per decision: move, mine, deposit, pickup,
attack, wait; plus an optional message (max 20 words) and optional reason
(max 25 words, logging only). Vision radius 5. Context per decision: rules,
current observation, own last 5 commands, last 10 team messages. Teammates'
positions and health are always shown.

MESSAGING ARM
communication: true (default) or false. When false, the prompt offers no
message field and says messages are off, and any message sent anyway is
dropped. The raw reply is still logged.

MODELS AND EXPERIMENT
The first study uses one LLM, not chosen yet. Adapters exist for openai (GPT),
google (Gemini), anthropic (Claude) and xai (Grok), which are future work.
groq (openai/gpt-oss-20b) is for pipeline testing only.
Model IDs in configs/models.yaml as "<FILL: exact model id>". Keys from
environment variables loaded from .env (OPENAI_API_KEY, GEMINI_API_KEY,
ANTHROPIC_API_KEY, XAI_API_KEY, or the names in each provider's docs).
Same prompt, sent as ONE user message with no system role, for every
provider. Max output 200 tokens. Temperature 0.3 where supported, else the
provider default (recorded). Lowest or off reasoning setting for every
provider (recorded). No provider-specific JSON mode: plain instruction plus
a tolerant parser. Matrix: P (0, 30, 60, 90) with messages on, plus P = 0 and
90 with messages off, x seeds; same seeds everywhere; for each seed all cells
run in random order. A separate comprehension check tests whether the model
understands P.

RUN FOLDER: runs/<experiment>/<model>/P<value>/seed_<n>/
(P<value>_nocomm when messages are off)
config.yaml (resolved config, commit hash, package versions, model id and
settings, dates), events.jsonl, frames.jsonl, llm_calls.jsonl, summary.json
(written last, via temp file and rename). Logs are written every game second.
A match that cannot finish has aborted.json and no summary.json; analysis
ignores it and a batch reruns it. An earlier LLM run in the same folder is
moved to seed_<n>_old_<k>.

FAILURES
An unusable reply (bad JSON, refusal, cut off) gets one retry, then counts as
wait: that is the model's own failure, and both replies are logged. A provider
failure (rate limit, timeout, server error) is retried up to 5 times with
growing waits, then the match is aborted. It never becomes a move.

FRAMES (frames.jsonl, one line per second)
{t, zone_open, warning, zone_changes_in,
 scores:{A:{gross,deaths,net},B:{...}},
 agents:[{id,x,y,hp,alive,respawn_in,inv:{resource:n},cmd,msg}],
 veins:[{id,res,x,y,ready,ready_in}], dropped:[{x,y,items}],
 events:[{type,...}]}

EVENTS: tick_state, decision, move, enter_zone, leave_zone, mine_start,
mine_done, deposit, attack, hit, death, respawn, pickup, message.

METRICS (per match)
zone_share = agent-seconds inside the central zone while open / (3 x 300).
entries, solo_entries, group_entries (entry with a teammate entering within
5 s, counted once per cluster), group_entry_share (group / all clusters;
undefined without entries), group_entry_chance (the share expected if agents
chose open windows independently), gross, deaths, net, premium_share,
messages_joint_trip (messages only, not private reasons), penalty_mentions, invalid_rate, mean_latency_s,
tokens_in, tokens_out, completed.

WORKING RULES
1. The engine is deterministic given config, seed and commands.
2. The engine never calls an LLM, and never imports the viewer.
3. No numeric game parameter in code outside the config.
4. Write tests alongside code; report results.
5. No state carries over between matches.
6. Secrets never appear in code, logs, snapshots or git.