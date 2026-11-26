# Audit Trail — CA / Legal Review Note (Stage 7C)

**Status:** Engineering note for CA/legal review. **This is not a legal compliance
certification.** It describes what the system does technically so a Chartered Accountant
and legal advisor can assess sufficiency under Indian law.

## Applicable requirements (for the reviewer to assess)

- **Companies Act 2013, Section 128** — proper books of account, retained for 8 years,
  available for inspection.
- **Companies (Accounts) Rules 2014, Rule 3(1)** and its provisos — books kept in
  electronic mode must use accounting software with an **audit trail (edit log)** that
  records each change with date, **cannot be disabled**, and is **preserved**; plus the
  rules on **daily backup** of books kept in electronic mode (including servers physically
  in India where applicable).

## What the system provides today

1. **Append-only audit log** (`audit_logs`): rows are written, never updated or deleted
   in application code (`record_audit`). Each row carries actor (`actor_id`/`actor_name`),
   timestamp (`at`, timezone-aware), `action`, `entity`, `entity_id`, and a JSON `detail`
   that holds before/after values where the caller supplies them.
2. **First-class tenant attribution (added in Stage 7C):** nullable `company_id` and
   `factory_id` columns (indexed) now let the audit trail be queried and segregated per
   company/factory without parsing JSON. Historical rows written before this change remain
   `NULL` — attribution is **not** back-filled with inferred values; where it was recorded,
   it is still present inside `detail`.
3. **Posted-document protection:** posted vouchers are not edited in place; corrections go
   through controlled reversal, and reversals are themselves recorded.
4. **Cutover tamper-evidence:** the opening cutover uses SHA-256 **hash-chained** events
   and versioned, content-hashed snapshots (`opening_cutover*`), giving tamper *evidence*.

## Limitations the reviewer must weigh (stated honestly)

- **Tamper-evidence, not tamper-proof.** The hash chain and append-only discipline are
  enforced in the application layer. A party with direct database privileges (DBA / server
  root) could still alter rows and, for the cutover chain, recompute hashes. Rule 3(1)'s
  intent (an edit log that cannot be disabled) should be reinforced operationally:
  least-privilege DB access, separation of duties, and independent off-box backups.
- **Coverage is per-call.** `record_audit` is invoked at defined control points (postings,
  approvals, reversals, returns, cutover). A reviewer should confirm the set of audited
  actions matches the statutory "each change to books of account" expectation for the
  transactions in scope; actions without a `record_audit` call are not in the trail.
- **Historical attribution gaps.** Rows predating Stage 7C may have `company_id` only in
  `detail` (or not at all). This is disclosed, not hidden.
- **Backups.** Rule 3(1) backup obligations are an **operational** control. The repo
  documents and drills PostgreSQL backup/restore (`docs/POSTGRES_VALIDATION.md` §6c,
  `scripts/backup_restore_drill.sh`), but *scheduling, retention, off-site/in-India
  location, and access restriction* must be implemented and evidenced on the production
  infrastructure and signed off by the company.

## Items requiring CA / legal sign-off (not decided here)

| Item | Decision needed |
|---|---|
| Set of audited actions | Confirm it covers every change to books of account that the statute requires to be logged. |
| Retention | Confirm ≥8-year retention of `audit_logs` and accounting data, and that pruning/rotation policies do not violate it. |
| Backup regime | Approve daily backup schedule, retention, location (India where required) and restricted access. |
| Tamper controls | Accept the application-layer tamper-evidence model plus the operational DBA controls, or require stronger (e.g. WORM storage, external log shipping). |
| DB privilege model | Approve who may access the database directly and how that is controlled/audited. |

**No compliance certification is issued.** Engineering can prepare evidence (audit-trail
schema and sample exports, backup/restore drill output, posted-voucher reversal examples)
on request to support the CA/legal review.
