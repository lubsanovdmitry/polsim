# POLSIM — Political Country Simulator
## Design Document v0.3

---

## 1. Concept

A living political sandbox where every actor — government, parliament, institutions, media, civil society — is an LLM running autonomously. The player has no fixed role. Instead they observe the simulation unfold and can **hijack any actor temporarily**, speak or act as them, then release control and watch the consequences ripple.

Closest references: *Crisis in the Kremlin* (faction management), *Democracy* (policy systems). This sits between both, with emergent drama replacing scripted events.

---

## 2. Core Design Pillars

- **Autonomous by default** — the simulation runs without player input. Things happen, actors react, conditions shift.
- **Hijack as intervention** — the player's only direct power is temporary possession of any actor.
- **Statute-based legality** — law lives in written documents. The Court interprets statute, not common law. Parliament is supreme.
- **Emergent drama** — no scripted storylines. Drama emerges from actor interactions, state conditions, and injected events.
- **Simple state scope** — unitary state, parliamentary system, small cabinet, 3-5 parties. Mid-sized European democracy scale.
- **Institutional imperfection** — the legal and institutional layer is deliberately incomplete. Gaps, conflicts, and ambiguities are features, not bugs.

---

## 3. Setting

- **Scale**: Small unitary state (~3-5 million population equivalent)
- **System**: Parliamentary democracy, single chamber
- **Economy**: Mixed, with independent Central Bank
- **Tone**: Realistic but with quirks — actors develop obsessions, unexpected alliances form, institutions behave imperfectly

---

## 4. Actor Ecosystem

### 4.1 Government (Cabinet)

| Actor | Role | Default Personality Axis |
|---|---|---|
| Prime Minister | Head of government, public face | Pragmatic ↔ Ideological |
| Finance Minister | Fiscal policy, budget | Hawk ↔ Dove |
| Interior Minister | Security, civil order, police | Authoritarian ↔ Liberal |
| Foreign Minister | External relations, treaties | Isolationist ↔ Internationalist |
| Policy Minister x2 | Domain-specific (health, labor etc.) | Varies per generation |

Cabinet members argue in **private sessions** (transcripts visible to player). They can undermine each other, form internal alliances, and leak to media. One minister is always a **wildcard** — slightly misaligned agenda from the party line.

**Cabinet cohesion** is a tracked stat. High cohesion means ministers back each other publicly even when disagreeing privately. Low cohesion means internal disputes leak out, ministers contradict each other, government looks chaotic. Cohesion erodes through policy defeats, scandals, resource competition between ministries, and personal relationship breakdowns.

### 4.2 Parliament

| Actor | Description |
|---|---|
| Ruling Party | Internal tensions, backbenchers who can revolt. |
| Main Opposition | Coherent enough to challenge, divided enough to exploit. |
| Kingmaker Party | Small, holds balance of power, knows it, uses it constantly. |

Parliament is the richest debate space. Factions respond to bills, to each other's speeches, to public mood. Debate can shift opinion even without changing votes.

**Splits and mergers**: Party splits are out of scope at launch — too architecturally expensive. **Mergers** are modeled as guaranteed coalitions: two parties combine into one actor with unified leader, combined seats, blended policy position. **Defections** — individual MPs or small blocs crossing the floor or going independent — are the pressure valve instead of formal splits. A party with critically low cohesion loses seats to independents gradually.

### 4.3 Independent Institutions

| Actor | Role | Activation |
|---|---|---|
| Supreme Court | Reviews constitutionality of legislation | Triggered by challenge filing |
| Central Bank | Monetary policy, interest rates | Triggered by inflation/economic events |
| Electoral Commission | Elections, campaign violations, redistricting | Triggered by election cycle, complaint, or fraud allegation |

All three are **dormant until triggered**. Their power derives entirely from perceived neutrality — institutional legitimacy is a tracked stat. If it erodes they become just another political actor.

**Court specifics**: Statute-based system only. Parliament is supreme. Court cannot invent law, only interpret it. Quality of legislative drafting matters strategically — vaguely written laws invite interpretation disputes. Challengers must argue specifically what constitutional provision is violated. Vague challenges get dismissed procedurally.

**Central Bank specifics**: Governor has fixed-term appointment inherited from previous government. Makes rate decisions on own schedule regardless of political convenience. Formal independence, practical pressure — Governor's backbone is a personality trait. Communication is its own tool — carefully worded statements move markets and force other actors to respond.

**Electoral Commission specifics**: Activated by scheduled elections, campaign finance complaints, result margin below constitutional threshold, or any actor publicly alleging fraud.

### 4.4 Civil Society

| Actor | Domain | Activation Trigger |
|---|---|---|
| Trade Union | Labor, wages, employment | Labor policy, unemployment spike, own threshold |
| Business Lobby | Tax, regulation, trade | Fiscal policy, regulatory changes |
| Media Outlet | Amplification, scandal, framing | Any politically significant event |

Civil society actors are **semi-autonomous** — they monitor their own trigger conditions and act when thresholds are crossed without waiting for the GM or event router.

**Media as special case**: Media doesn't create events — it decides which events are visible and to whom. Same event, different editorial choices, different political realities. A populist tabloid amplifies whatever generates heat. An opposition newspaper amplifies whatever damages the government. Media is an actor with its own agenda, not just a display layer.

### 4.5 External Actors

| Actor | Role |
|---|---|
| Neighboring State | Stat-driven behavioral model. Trade disputes, diplomatic incidents. Optional — can be excluded from a session. |
| International Body | IMF/EU equivalent. Appears when economy misbehaves. Offers conditionality. |

**Neighboring state specifics**: Internal politics modeled as tracked stats (internal cohesion, leadership stability) that produce behavioral outputs toward the player's country — no LLM actors, no player hijack access. Low internal cohesion → more aggressive external posture (diversionary logic). Leadership change → policy shift. Economic crisis → treaty renegotiation. If a neighboring state becomes dramatically central to a specific simulation, it can be upgraded to a medium-detail LLM actor reactively, same logic as civil society upgrades. Can be omitted from a session entirely without breaking anything.

---

## 5. Actor Architecture

### 5.1 Tiered Detail Levels

Not all actors warrant equal complexity. Detail level is assigned based on centrality to ongoing simulation activity.

**High detail** — PM, Finance Minister, party leaders. Speak constantly, drive major events. Rich personality, full internal state, high context budget per call.

**Medium detail** — other cabinet ministers, Central Bank governor, union leader. Named characters, defined personality, simpler internal state. Activated less frequently.

**Low detail** — media outlet, business lobby, backbencher pressure. No named leader initially. Behavioral rules and aggregate stats only. **Upgrades to named character** if they become dramatically relevant. Complexity added reactively, not preemptively.

### 5.2 Internal State (per actor)

Each actor carries a persistent state object injected into every LLM call:

```
{
  stress: 0-100,              // High stress = more erratic, less diplomatic responses
  loyalty: 0-100,             // To government/party/own interests
  leader_stability: 0-100,    // How secure the leader is (collective actors)
  internal_cohesion: 0-100,   // How unified the collective is (collective actors)
  agenda: [...],              // Things they want to push
  relationships: {            // Per other actor
    trust: 0-100,
    rivalry: 0-100,
    reason: "string"          // Why the score is what it is
  },
  recent_history: [...]       // Last N interactions, summarized
}
```

### 5.3 Collective Actor Internal Dynamics

Every collective actor has a **leadership figure** plus an **internal pressure system** modeled by two numbers: leader stability and internal cohesion. These are injected into the leader's context — they color how the leader speaks and decides without requiring separate faction LLMs.

**Faction pressure**: Internal tendencies modeled as aggregate satisfaction scores, not individual characters. The leader must keep enough factions satisfied to maintain stability.

**Warning signals before crisis**: When stability drops, visible signals appear before formal challenge — off-message interviews, faction meetings that leak to press, defensive cabinet reshuffles.

**Leadership replacement**: When stability hits critical threshold, a challenge event fires. Challenger generated with name, contrasting trait, faction origin. Resolves probabilistically over one week. New leader takes over with reset stability, slightly shifted policy position, and partially reset relationship scores — old deals were with the previous leader.

**Death and forced resignation**: Routed through the same leadership replacement mechanic, without the one-week contest period — replacement is immediate. Two things persist to the successor: institutional relationships (the Central Bank governor remembers what the ministry agreed to, not just who agreed to it) and the permanent event record. Personal relationships reset — a PM who relied on a loyal Finance Minister must rebuild that trust with someone who owes them nothing. If the player is currently hijacking an actor who dies or is forcibly removed, the hijack ends immediately and the player is ejected to observer status. Actions taken during the hijack remain in the permanent record and shape the successor's inherited situation.

**Kingmaker party**: Smaller parties have more fragile dynamics. Members are more ideologically motivated — betraying core values has immediate internal consequences.

**Union wildcard**: If union leadership signs a deal that membership rejects, a wildcat strike can happen — action the leadership didn't authorize and can't control.

### 5.4 Personality Traits

Each actor gets one primary trait that creates friction:

- **Ambitious** — will undermine others to advance
- **Paranoid** — interprets neutral actions as hostile
- **Principled** — refuses to compromise core positions even when costly
- **Corrupt** — has private interests misaligned with public role
- **Idealistic** — pursues long-term goals at short-term cost

### 5.5 Leadership Character Generation

Each leader generated at simulation start with: name, brief biography, core personality trait, ideological position, one defining ambition, one defining vulnerability. The mismatch between leader character and current situation is what generates drama.

**Long-term evolution**: Leaders change over time. A few sentences added to their character anchor periodically — not just what happened to them but what it did to them.

### 5.6 Relationship Evolution

Relationships shift through accumulated history. Actors are aware of their own scores — injected as context with a reason string. **Asymmetric memory**: long memory for betrayals, short memory for reconciliations. Betrayals are permanent character anchor entries.

**Private evaluations**: Periodically actors evaluate each other privately and honestly. These are injected back into relationship context, allowing the LLM to maintain negative assessments it might otherwise soften.

---

## 6. Event System

### 6.1 Three-Layer Event Generation

**Layer 1 — Procedural**: Small, frequent, low-stakes events from weighted probability tables. Background noise. Weights update based on current indicators.

**Layer 2 — Game Master LLM**: Dedicated model outside the simulation. No faction, no agenda. Generates contextually appropriate medium events 1-2 times per game week. Waits until internal dynamics stall before injecting — most activity should be actors responding to each other first.

**Layer 3 — Player-triggered**: Player manually injects events via GM panel. Other actors cannot distinguish player-triggered from GM-generated.

**Scheduled events**: Elections, budget season, international summits. On calendar regardless of other layers.

### 6.2 Game Master LLM

**What the GM is**: A force of nature, not a player. No stake in any outcome. Only asks — is this simulation generating interesting, realistic, coherent drama?

**What the GM controls**: Only things with no actor origin — economic shocks, natural events, external geopolitical shifts, information surfacing. Anything where you couldn't point to a specific actor and say *they did that*.

**GM and actors**: The GM surfaces raw material. Actors decide what to do with it. The GM might surface the underlying fact ("evidence of financial irregularity exists") and the media actor decides what to do with it based on their own editorial logic.

**Constraints**:
- Cannot fire high-severity events too frequently
- Events must be plausible given current state
- Sometimes does nothing — stability is valid
- Does not control actor responses, only the situation they respond to
- Very reluctant to push toward constitutional referendums — these should feel genuinely rare

**Optional quirk**: GM personality randomly assigned at session start — economic crisis GM, scandal GM, foreign pressure GM. Same engine, different dramatic flavor.

### 6.3 Event Routing

A rules engine (not LLM) decides which actors get woken up. Domain tags determine relevance. Only relevant actors called — keeps token costs manageable.

**Wave structure**: First wave is direct stakeholders. Their responses trigger secondary reactions. Usually dies out by wave two or three — cascades emerge without explicit scripting.

---

## 7. Timing & Pacing

**Week cycle** as outer loop. Within each week, events trigger cascading reactions before the summary closes — the player sees the full chain.

**Real-time feel**: ~One significant event per 30-60 seconds of real time. 2-4 relevant actors respond in parallel. 5-10 seconds per event cluster. Watchable like a news ticker.

**Weekly digest**: Narrative summary every 7 game days. Not a hard stop — just a recap.

**Pause**: Player can freeze at any moment to read, think, or prepare a hijack.

---

## 8. Document & Legal Layer

### 8.1 Document Hierarchy

| Document Type | Amendment Difficulty | Notes |
|---|---|---|
| Constitution | Supermajority + referendum | Sets rules of the game itself |
| Organic Laws | Supermajority | Laws implementing constitutional provisions |
| Statutory Codes | Simple majority | Tax, criminal, labor law etc. |
| Active Legislation | Simple majority | Accumulates over time |
| Executive Orders | PM/Cabinet unilateral | Fast but weak, reversible by parliament |
| International Treaties | Complex, negotiated | Constrain domestic policy |
| Recorded Conventions | Not law | How gaps have been resolved in practice — politically binding, legally meaningless |

### 8.2 Retrieval Layer

Documents stored as structured text — LLMs need to read and reason, not check flags.

**Automatic retrieval**: Event router classifies domain → relevant chunks injected into actor context. Constitution always included if relevant.

**Actor-initiated retrieval**: Careful personality actors query the store mid-reasoning. Reckless actors wing it and sometimes get the law wrong — realistic and creates conflict.

**Memory hierarchy**: Recent legislation in full → older legislation as paragraph → very old as single sentence → cold vector store for deep retrieval.

**Propagation delay**: Actors called just before an amendment might still reason from old law. Intentional.

---

## 9. Institutional Imperfection

One of the most distinctive design elements. Real legal systems are partially specified — written at specific historical moments, full of gaps nobody thought to fill, and provisions that only conflict when unanticipated conditions arise simultaneously.

### 9.1 Three Categories

**Gaps** — the constitution or statute doesn't address a situation at all. A constitutional conference is required but the organic law specifying how to convene one was never passed.

**Conflicts** — two provisions that each make sense individually but produce an impossible situation together.

**Ambiguities** — a provision exists but its meaning is genuinely contested. Both sides read it to support opposite positions and both readings are defensible.

### 9.2 Discovery

Gaps are discovered through events creating situations nobody has navigated before. The retrieval layer returns empty or incomplete. This surfaces as an event — a procedural question that needs answering, not yet a crisis.

**Surfacing without system notification**: Gaps never surface as UI alerts or system messages. They surface through actor behavior and political embarrassment. The Court issues a statement that it cannot rule because the relevant organic law was never enacted. The PM is asked a question at PMQs they cannot answer cleanly. The Electoral Commission Chair calls a press conference to announce uncertainty about their own authority. The weekly digest notes procedural questions that have been raised but not resolved, in the same tone as any other ongoing political story. The gap is a news event, not a bug report.

### 9.3 Resolution Pathways

**Political convention** — informal consensus. Recorded as a Convention in the document layer. Legally meaningless, politically powerful.

**Executive improvisation** — government acts and dares anyone to challenge it. Creates fait accompli.

**Court interpretation** — Court finds existing text. If genuinely nothing there, Court says so — which is itself a crisis.

**Emergency legislation** — fast but messy. Reflects current political balance, not careful constitutional design.

**Constitutional amendment** — right answer, slow. Gap remains open during the months it takes.

### 9.4 Shadow Precedent

Even in a statute system, informal precedent accumulates. "We've always done it this way" carries enormous practical force. Recorded Conventions are a separate document category — not law, but actors can cite them and other actors can contest their authority.

### 9.5 Actor Responses to Imperfection

Same gap, completely different behavior based on personality:
- **Principled** — pushes for slow proper solution even when inconvenient
- **Opportunistic** — immediately asks how the gap benefits them
- **Cautious** — does nothing and hopes someone else takes responsibility
- **Legalistic** (Court, Electoral Commission) — refuses to act outside clearly specified authority. Would rather the system seize up than exceed mandate.

### 9.6 Deadlocks

Two actors with constitutional authority in direct conflict, no resolution mechanism. **The simulation lets deadlocks persist.** Not resolved automatically. Real deadlocks last months. Resolution requires someone blinking, an external shock, or escalation that destroys one actor's legitimacy.

---

## 10. Elections & Referendums

### 10.0 Constitution Generation

The constitution is generated at session setup, before the simulation runs. This is a separate step from the GM — a one-time generation, not an ongoing actor.

**Default**: LLM-generated from player-specified parameters. Parameters are dramatic flavor inputs, not full authorship — things like "weak emergency power constraints" or "strong judicial review" or "ambiguous dissolution procedure." The generation prompt explicitly targets the three-category structure from section 9.1: roughly 60% tight provisions (things that must work cleanly for the simulation to run), 30% deliberately vague (provisions that look specified but contain loaded ambiguities), and 10% genuinely absent (things the drafters didn't anticipate). A constitution that is too clean defangs the institutional imperfection layer.

**Player upload**: Players may substitute their own document. The simulation treats it as authoritative regardless of content. A player who writes a constitution with no judicial review mechanism is playing a different game — that's valid.

**GM personality pairing**: Constitution character and GM personality are both assigned at session start and together set the dramatic tone before the first event fires.

### 10.1 Elections

**Scheduled** — on constitutional timer. Simulation shifts into campaign mode 4-6 weeks before. Actors position, policy becomes performative, Electoral Commission activates.

**Snap** — triggered by government collapse. Chaotic — nobody was positioned. Kingmaker has enormous leverage in deciding whether to support an alternative government or force the election.

**Result resolution**: Probabilistic model using approval ratings, economic indicators, recent events, party cohesion. Randomness included because elections are genuinely unpredictable. Results can trigger internal party leadership challenges in losing parties.

**Campaign mode as distinct simulation state**: Policy promises create future obligations. Parties signal coalition willingness or opposition. Unusual cross-actor alliances form.

### 10.2 Referendums

**Automatic triggers**:
- Constitutional amendment — always, no exceptions
- Major sovereignty questions

**Conditional triggers**:
- Statutory provision — certain laws written with referendum-dependency clause
- Popular initiative — civil society collects enough signatures
- Government choice — PM calls voluntarily (historically dangerous — can destroy the government that called it)

**Campaign dynamics**: Yes/no creates unusual cross-party alliances. Ruling party might split publicly — rare visible cabinet breakdown. Question framing is itself contested — Electoral Commission rules on fairness.

**Outcome weight**: Referendum results calcify into the simulation's landscape. A government can reverse a policy it passed. A referendum result is almost impossible to revisit. Narrow results (51-49) settle nothing — they move the fight to different terrain.

**Constitutional referendum**: Rare, high-drama, existential for some actors. GM very reluctant to generate conditions pushing toward these.

---

## 11. Society

Society is modeled as overlapping population segments — a pressure system, not individual citizens.

### 11.1 Population Segments

| Segment | Primary Sensitivities |
|---|---|
| Urban working class | Wages, cost of living, public services |
| Rural population | Agricultural policy, cultural issues, being ignored |
| Young educated | Opportunity, housing, social freedoms |
| Business owning class | Regulation, taxes, stability |
| Pensioners | Benefits, healthcare, social order |
| Minority groups | Rights, representation, security |

Each segment has satisfaction, stress, and trend direction — numbers, not LLMs. Different policies hit different segments differently. No government can fully satisfy all simultaneously.

### 11.2 Dissatisfaction Escalation Ladder

1. **Passive** — visible in polls only
2. **Voice** — petitions, civil society amplification
3. **Exit** — emigration, capital flight; quiet but economically consequential
4. **Protest** — visible, disruptive, forces response
5. **Strike** — economic cost immediate, creates deadline
6. **Disorder** — riots; politically toxic, forces Interior Minister's hand
7. **Organized resistance** — sustained, structured; crisis event of own category

Each level requires worse conditions to reach and is harder to de-escalate.

### 11.3 Migration

**Emigration**: Slow bleed. Young educated leave first. Reduces tax base, changes demographics. Hard to reverse even if conditions improve.

**Brain drain**: Long-term economic capacity degrades even when short-term GDP looks fine. A consequence that arrives years after the conditions that caused it.

**Immigration**: Labor shortages attract workers. Politically contentious before it becomes economically significant.

### 11.4 Crime

Symptom of underlying conditions, not standalone mechanic. High youth unemployment → property crime. Weak rule of law → organized crime fills vacuum. Affects business confidence, Interior Minister pressure, population distribution, and international body assessments.

### 11.5 Public Mood as Weather System

Society's mood is a composite different actors read differently. PM reads aggregate approval. Union reads labor segment satisfaction. Opposition looks for which segments are most discontented and reachable. Media decides whose mood is the best story. Same social reality, four different political readings.

### 11.6 Society Feedback Channels

- Electoral pressure — segment satisfaction feeds directly into election probabilities
- Civil society activation — union, lobby, protest movement emerge from segment conditions
- Economic behavior — consumption, investment, migration aggregate into indicator movements
- Institutional legitimacy — if enough segments are sufficiently dissatisfied simultaneously, trust in institutions degrades. A government can survive low approval. It cannot survive a population that stops believing institutions are worth engaging with.

---

## 12. Context & Memory Management

### 12.1 Three Memory Layers

**Hot** — last 2-3 weeks, full detail. Always injected.

**Warm** — last 3-6 months, compressed summaries. ~600 tokens. Always injected.

**Cold** — everything older. Vector database. Retrieved only when specifically relevant.

Compression is automatic and scheduled. Weekly: last week's hot → warm summary. Monthly: old warm → cold.

### 12.2 Approximate Token Budget Per Actor Call

| Component | Tokens |
|---|---|
| Identity + personality + character anchor | ~200 |
| Current indicators | ~100 |
| Warm memory summary | ~600 |
| Relationship scores + reason strings | ~400 |
| Retrieved legal chunks | ~300 |
| Hot memory recent events | ~600 |
| Current event being responded to | ~200 |
| **Total** | **~2400** |

### 12.3 Character Anchors

Small unchanging block injected every call regardless of history. ~150 tokens. Contains: core ideology, defining personality trait, one or two formative backstory events, current defining ambition, current defining vulnerability. Everything else can compress and drift — this keeps actors recognizably themselves across a long simulation.

### 12.4 Memory Structure

Shared factual record of events with a **perspective layer** per actor — same facts, different framing based on whose side they were on. Cheaper than fully separate memories, richer than pure shared memory.

---

## 13. Preventing AI Political Correctness

LLMs default toward consensus, diplomatic hedging, and de-escalation. Several techniques work together to counter this.

### 13.1 Reframe What the Actor Is Doing

Don't ask the LLM to "play a politician." Ask it to **defend a position under pressure**. Specificity is the enemy of political correctness — concrete history, concrete grievances, concrete stakes produce concrete behavior.

### 13.2 Ideology as Worldview, Not Label

Don't say "conservative." Give them a fully reasoned worldview — why they believe what they believe, what experiences formed it, what they've seen that confirmed it. Every actor's ideology should be equally coherent and equally genuine. The LLM shouldn't implicitly treat one worldview as reasonable and another as performance.

**Test**: Could this character plausibly appear as the protagonist of a story written by someone who agrees with their worldview?

### 13.3 Give Them Something to Protect

A politician who believes in fiscal conservatism is generic. A Finance Minister who watched their country's economy collapse in childhood, who has staked their entire career on preventing that again — that character has something real to defend.

### 13.4 Explicit Permission to Be Difficult

Directly in system prompt: *"You do not seek consensus. You do not soften your position to avoid conflict. When you disagree you say so clearly. When you are angry you show it. When you see an opportunity you take it even if it is not polite."* LLMs respond to explicit permission more than expected.

### 13.5 Named Specific Antagonists

"You distrust the Interior Minister specifically because he undermined your budget proposal last month and you believe he did it deliberately." Named, specific, recent. Concrete reason to be difficult rather than general instruction to have conflict.

### 13.6 Two-Stage Generation for Key Responses

Generate private internal monologue first, then public statement. The gap between private thought and public speech is where authentic character lives.

### 13.7 Legitimize Self-Interest

Frame self-interest as duty: *"Your survival in this role is itself valuable. You represent millions of people who voted for your position. Abandoning your principles would be a betrayal of them."* Self-interest becomes principled. The LLM can execute it without the implicit training brake activating.

### 13.8 Modeling Corruption

Frame corruption as rational risk management: *"You have made certain arrangements over the years that require the current regulatory environment to remain stable. You are not a bad person — you made decisions that made sense at the time and now you are protecting them."* Allows genuine self-interested behavior without redemption arcs.

### 13.9 Sustained Antagonism

Inject relationship history as ongoing present reality, not historical fact. Not "the Finance Minister opposed you last month" but "the Finance Minister's opposition last month confirmed what you have long suspected — they see you as a threat and will act accordingly. You have not forgotten and you are watching."

---

## 14. Core Mechanics Summary

### 14.1 Tracked Indicators

| Indicator | Affects |
|---|---|
| Approval Rating | Backbencher loyalty, election prospects |
| Parliamentary Confidence | Government survival |
| GDP Growth | Budget revenue, public mood |
| Inflation | Central Bank behavior, cost of living |
| Unemployment | Union activation, segment satisfaction |
| State Budget | Policy feasibility |
| Institutional Trust | Court/Commission legitimacy |
| Emigration Rate | Long-term economic capacity |
| Crime Rate | Business confidence, Interior Minister pressure |

### 14.2 Policy Path

Proposal → Cabinet discussion → Parliament debate → Vote → Implementation (delayed, noisy effects) → Possible constitutional challenge

### 14.3 Hijack Mechanic

Possess any actor temporarily. Cannot hijack multiple simultaneously. Leaves residue — behavioral and relationship artifacts. When possessing an actor, player gains access to what that actor knows — information asymmetry is part of the value.

**Transcript access**: The player has full read access to all private transcripts and internal discussions at all times, regardless of hijack history. POLSIM is fundamentally a spectator experience — the player watches a living system. Information is not gated. The hijack mechanic's value is in *acting* as an actor, not in unlocking their inbox. Information asymmetry lives on the action side, not the observation side.

---

## 15. Scope Boundaries

- No military mechanics
- No regional/federal structure
- No tech trees or unlockables
- No victory condition — pure sandbox
- No common law / precedent accumulation in Court
- No ethnic or colonial complexity
- No party splits (defections only)

---

## 16. Resolved Questions

| Question | Resolution |
|---|---|
| Player UI | Split view — live feed left, weekly digest right. Hijack panel always accessible. |
| Relationship granularity | Per actor pair with reason string |
| Electoral Commission triggers | Scheduled elections + complaints + fraud allegations + margin threshold |
| GM personality | Randomly assigned at session start, visible to player |
| Context window budget | ~2400 tokens per actor call |
| Long simulation history | Three-layer hot/warm/cold memory with scheduled compression |
| Party splits | Out of scope — defections as pressure valve instead |
| Death / forced resignation | Routes through leadership replacement mechanic without one-week contest. Institutional relationships persist to successor; personal relationships reset. Player ejected from hijacked actor immediately; residue remains. |
| Minimum viable constitution | LLM-generated at session setup with player flavor parameters. Explicitly targets three-category structure: ~60% tight, ~30% deliberately vague, ~10% genuinely absent. Player upload also valid. |
| Surfacing institutional gaps | Always through actor behavior and political embarrassment, never via system notification or UI alert. |
| Private transcript access | Full read access always. No gating. Information asymmetry lives on the action side (hijack), not the observation side. |
| Neighboring state internal politics | Stat-driven only — tracked numbers producing behavioral outputs, no LLM actors, no hijack access. Optional per session. Upgradeable to medium-detail LLM actor if dramatically necessary. |

---

*Document status: Active design. Core systems defined. Implementation details pending.*
*Session: 3 of ongoing design conversations.*