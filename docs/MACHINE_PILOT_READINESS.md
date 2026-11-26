# Machine & Scale Integration — Pilot Readiness (Stage 7E)

**Status:** Foundation hardened where safe; **real supplier-cloud integration is BLOCKED on
the machine supplier's API documentation and credentials.** No supplier API, auth scheme or
payload format has been invented. Live connectivity is **not** claimed.

---

## 1. What exists today (verified)

| Capability | State | Evidence |
|---|---|---|
| Machine master + factory attribution | Present | `masters.Machine` (`machine_type`, `factory_id`, `company_id`, `code`) |
| Knitting machine telemetry model | Present | `hardware.KnittingMachineLog` (`machine_process_logs`): status RUNNING/STOPPED/IDLE, `produced_kg`, `rpm`, `run_minutes`, `downtime_minutes`, `stop_reason`, `log_time`, `operator` |
| Weighing scale + reading model | Present | `hardware.WeighingScale`, `hardware.ScaleReading` (`weight`, `unit`, `stable` flag, `reference_type` ROLL/BATH, `reference_id`, `captured_at`) |
| External-event de-duplication | Present | DB unique constraints `uq_machine_log (company_id, external_log_id)` and `uq_scale_reading (company_id, external_reading_id)`; ingest skips re-delivered ids (idempotent) |
| Wrong-machine rejection | Present | `ingest_knitting_logs` counts logs for an unknown machine code as `failed`, inserts nothing |
| Vendor-neutral ingestion + adapter seam + simulator | Present | `services/hardware.py`: `ScaleReadingMsg`/`KnittingLogMsg`, `WeighingScaleAdapter`/`KnittingMachineAdapter` Protocols, dev simulators, ingest endpoints |
| Efficiency summary | Present | `knitting_machine_summary` (run/downtime/produced/stops/efficiency%) |
| **Stale-telemetry detection (added Stage 7E)** | **Added** | `hardware.telemetry_health()` + `GET /api/hardware/telemetry-health` → per-machine FRESH/STALE/NO_DATA from stored `log_time`; read-only, tested |
| No automatic side-effects | Verified | Telemetry/scale ingestion performs **no** yarn issue, stock-layer creation, accounting posting or production-order closure. Confirmed by code and by `test_telemetry_health.py::test_telemetry_health_has_no_side_effects`. Telemetry is **monitoring evidence only.** |
| Authoritative Roll ID generator | Present (reused) | `manufacturing/roll_identity.new_greige_roll_id` / `new_dyed_roll_id` — the single source of Roll IDs |

**Stage 7E change in this commit:** added read-only stale-telemetry detection (service +
endpoint + tests). No speculative connector, auth, or payload code was added, because that
would require inventing the supplier API.

## 2. What is missing / BLOCKED on the supplier (do not build until supplied)

These require the supplier's real API contract and are intentionally **not** implemented,
to avoid fabricating a protocol that will not match the device cloud:

- **Supplier API connector** (base URL, environment, versioning).
- **Authentication & secure credential handling** (scheme unknown — OAuth? API key? mTLS?).
- **Transport**: webhook push vs polling vs streaming; rate limits.
- **Event model**: supplier event id semantics, ordering guarantees, timestamp timezone.
- **Retry / outage buffering** and **historical backfill** (endpoint + pagination shape unknown).
- **Supplier machine-id ↔ ERP machine mapping** (needs the supplier's machine identifiers).
- **Roll-completion event → pending Roll ID → supervisor confirmation → registration → label**
  (the label step also depends on the protected printing module; interface only).
- **Weight-correction audit history** (original value, actor, timestamp, reason) — designed in §3,
  built alongside the confirmation workflow once the inbound contract is known.

## 3. Operational workflow design (to implement once the API is available)

```
1. Machine emits a roll-completion event (supplier cloud) ──▶ ingest (idempotent on event id)
2. ERP creates exactly ONE pending Roll ID via the existing authoritative generator
      • duplicate machine events (same external id) must NOT create a second Roll ID
      • an event for a machine/factory not mapped, or an implausible machine/roll pair, is rejected
3. Roll is weighed on the integrated scale ──▶ ScaleReading ingested (idempotent on reading id)
      • missing scale reading ⇒ roll stays PENDING (never auto-registers)
4. Supervisor confirms the weight (RBAC-gated)
      • a correction records original weight + actor + timestamp + reason; original is preserved
5. On confirmation the roll is registered (stock effect happens HERE, under human control —
   never automatically from raw telemetry)
6. The existing authorised label-printing workflow is invoked (printing module is protected;
   call it through its existing interface only — do not modify it)
```

Invariants (already enforceable with current models; to be wired at build time):
- De-dup by external id → no duplicate Roll IDs on event replay.
- Wrong machine/roll combination rejected.
- Missing scale reading leaves the roll pending.
- Telemetry never auto-issues yarn, creates stock, posts accounting, or closes production orders.

## 4. Supplier API dependency checklist (hand to the machine supplier)

- [ ] API documentation: endpoints, methods, versioning, environments (test + prod).
- [ ] Authentication method + how credentials are issued, rotated and scoped.
- [ ] Transport: webhook (push) vs polling vs streaming; delivery/retry semantics; rate limits.
- [ ] Payload schemas with units and field semantics: machine status, RPM, produced kg, run/down
      time, **roll-completion**, and scale/weight messages.
- [ ] Event identity: unique id, ordering, and timestamp timezone.
- [ ] Historical **backfill** endpoint (range + pagination) for outage recovery.
- [ ] Stable **machine identifiers** for the machine↔factory mapping table.
- [ ] Scale hardware: measurement units, stable-weight signal, accuracy/calibration spec.
- [ ] Secure credentials for the test environment (stored as secrets — never in the DB or code).

## 5. One-machine pilot plan (2–4 weeks) + acceptance criteria

**Setup:** map exactly one knitting machine + its scale to one factory. Ingest read-only.

**Weeks 1–2 (observe):** live telemetry flows read-only (no stock/GL effect). Use
`GET /api/hardware/telemetry-health` daily to confirm freshness; verify de-dup on replays.

**Weeks 3–4 (confirm loop):** enable roll-completion → pending Roll ID → scale →
supervisor confirmation → registration; reconcile count and weight against physical samples.

**Acceptance criteria (must all hold):**
1. ≥ 14 consecutive days of telemetry with < 2% missing samples (gaps explained by real downtime).
2. 100% de-duplication: no duplicate `KnittingMachineLog`/`ScaleReading`/Roll ID on replay or reconnect.
3. Every roll-completion yields exactly one pending Roll ID; no roll registers without a confirmed weight.
4. Supervisor confirmation required before any inventory effect; corrections preserve original weight + actor + timestamp + reason.
5. Weight reconciliation within an agreed tolerance (e.g. ±2%) against manual weigh samples.
6. Zero unauthorised automatic postings (verified by audit log: no telemetry-sourced vouchers/stock).
7. Outage recovery: disconnect/reconnect and backfill produce no double counting and no gaps after recovery.

## 6. Dependencies & decisions (for the register)

- **Supplier (external):** all of §4. Until delivered, the connector and the confirmation
  workflow remain unbuilt by design.
- **Management:** nominate the pilot machine/factory and the confirming supervisors; agree the
  weight tolerance and the pilot acceptance sign-off.
- **Does not block:** controlled UAT of the rest of the ERP (telemetry is monitoring-only and
  already safe). **Blocks:** declaring *manufacturing operations stable* on real machine data.
