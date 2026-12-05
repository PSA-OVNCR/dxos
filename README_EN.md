# DX-OS Trust Core

**Documents an organisation issues can be checked by anyone: was it really issued, has it been altered — even without trusting whoever runs the server.**

DX-OS Trust Core is an **open-source, headless core platform (Layer 1)** for the DX-OS Open-Core model. Applications that plug in
get single sign-on, storage and approval workflows, and are **forced to comply** with trust policies: no application can skip file
quarantine, access control or the four-eyes rule. Every important result is **independently verifiable**.

Entry for the **Vietnam Student Informatics Olympiad – Open Source Software 2026** (theme: *DX-OS Open-Core*). Apache-2.0.

> Tiếng Việt: [README.md](README.md) · Architecture: [ARCHITECTURE.md](ARCHITECTURE.md) · Build from source: [BUILD.md](BUILD.md) ·
> What has and has not been run for real: [Status](#status), at the end of this page

## Who it is for

| User | What they can do |
|---|---|
| **Recipient of a document** (no account) | Scan the QR code, pick the file they received: the browser hashes it locally and says **valid** or **does not match**, then checks for itself the **process** the document went through (malware scan, four eyes, personal-data review, what the AI did). The file never leaves the machine |
| **Issuing organisation** | Draft, route for approval and issue documents, or issue certificates in batches; the author cannot approve their own record; personal data is detected and masked |
| **Developer** | Write a new application with one `manifest.yaml` plus BPMN, **without touching the core** ([30-minute tutorial](docs/tutorial-app-30-phut.md), Vietnamese) |
| **Independent witness** | Run `dxos-witness` on their own machine: a rewrite of already anchored history is detected, even by an administrator |

Try it on the [public demo](https://dxos.v1.ovncr.vn/); step-by-step instructions per role: [user guide](docs/huong-dan-su-dung.md) (Vietnamese).

| Issued document with seal and QR code | Recipient check: an altered file "does not match" |
|---|---|
| ![App A: issued document with QR code](docs/evidence/web-live-2026-10-22/app-a-3-ban-hanh-qr.png) | ![Verification portal: altered file does not match](docs/evidence/verify-page-3-file-mismatch.png) |

Screenshots are from the real-browser run of 22 Oct 2026 against real services; all data shown is fictional.

## What is different

1. **A policy floor no manifest can lower.** A manifest that tries to turn quarantine off, borrow another app's role or use a guard
   outside the shared catalogue is rejected. `make vuot-rao` runs ten real attack scenarios against a running stack.
2. **A transparency log in the style of Certificate Transparency.** Every security event is a leaf of an RFC 6962 Merkle tree; tree
   heads are signed and **anchored to a public Git repository outside the server**; witnesses check consistency proofs.
3. **Offline verification, process included.** Each seal has a proof bundle that `dxos-witness verify-bundle` checks with public keys
   only. The bundle also carries the record's steps before sealing, each with an inclusion proof, so a recipient can check that the
   file was malware-scanned, that the final approver was not the author, and that personal data was reviewed, not only that the file
   is unchanged ([docs/pha-he.md](docs/pha-he.md), Vietnamese).
4. **Personal data can be erased while the seal stays valid** (per-record salted commitments; `:erase-pii`).
5. **Scanned PDFs are checked too**: pages without a text layer are OCR-ed with Tesseract on the server (nothing leaves it),
   then detected and redacted like any PDF; if OCR fails the original stays locked for a human reviewer ([docs/ocr.md](docs/ocr.md), Vietnamese).
6. **AI drafts, the core decides**: an AI agent is an identity with hard limits (floor policy F9). It drafts incoming-document
   records from text with personal data already masked, and the core refuses every attempt to submit, approve or reveal, even if
   the model was tricked by a prompt injection inside the document. A record the agent wrote cannot be submitted until a person has
   saved it (F10), and a supervision screen counts which fields clerks had to correct and which model build (digest) was used
   ([docs/tac-tu-ai.md](docs/tac-tu-ai.md), Vietnamese).
7. **Record lineage straight from the ledger**: created, uploaded, quarantined, approved, sealed, each step marked as logged,
   signed or publicly anchored ([docs/pha-he.md](docs/pha-he.md), Vietnamese).
8. **Seal keys bound to the organisation's domain**: the organisation publishes its seal keys on its own domain (like DKIM), and
   `dxos-witness verify-bundle --issuer-domain` catches a DX-OS server that impersonates the organisation's name
   ([docs/cong-bo-khoa.md](docs/cong-bo-khoa.md), Vietnamese).
9. **Stated limits**: server root, anchor-repository admins, the watermark being a deterrent only, the legal nature of the seal.

How the project was built, including the use of an AI assistant: [docs/cach-lam-va-ai.md](docs/cach-lam-va-ai.md) (Vietnamese).
Open tasks, including ones an outside contributor can pick up: [docs/viec-can-lam.md](docs/viec-can-lam.md) (Vietnamese).

## Architecture and documentation
A short architecture overview (three tiers, networks, upload flow, sealing and ledger, trust boundaries; Vietnamese):
[ARCHITECTURE.md](ARCHITECTURE.md). Documentation index on GitHub Pages: <https://psa-ovncr.github.io/dxos/> (**not enabled yet**, task V38; the page source is `docs/index.md`).
The detailed design is `docs/superpowers/specs/2026-10-20-dxos-trust-core-design.md` (Vietnamese).

## Layer 2: SDK, applications and verification portal
The user interfaces are static Vue 3 single-page apps built with Vite and served by Caddy from the `apps-static` volume.
They are clients of the core API only; every security decision stays in the core.

| Path | What it is | Source |
|---|---|---|
| `/apps/phong-ho-so/` | App A "Digital Records Room": documents, attachments with quarantine status, task inbox, PII review and erasure, seal with QR code, revocation, outgoing-document register | `apps/phong-ho-so/web` |
| `/apps/chung-nhan/` | App B "Digital Certificates": CSV import (including Excel CSV in UTF-8 BOM, CP1258, UTF-16), batch approval, certificate and print page | `apps/chung-nhan/web` |
| `/apps/verify/` | Verification portal: hashes the file and checks the proof bundle in the browser (the file never leaves the machine); compares against the anchor repository when built with `VITE_ANCHOR_RAW_BASE` | `verify-portal/app` |
| `/apps/verify-lite/` | The earlier minimal verification page (static HTML, no build), kept as a fallback | `verify-portal/minimal` |
| `/apps/van-ban-den/` | App C "Incoming documents": drafts created by the AI assistant (labelled; a clerk must save them before they can be submitted), PII review, leader's direction, lineage naming the AI's steps | `apps/van-ban-den/web` |
| `/apps/so-muon-sach/` | Example app of the 30-minute tutorial | `examples/so-muon-sach` |

Scope of App B (spec section 14): it is a system to **manage and verify electronic certificates** (certificates of event
participation). It is **not** a PKI certificate-issuing system, **not** a digital signature or digital-signature
certification service, and it does **not** issue diplomas or certificates of the national education system. The "digital
seal" is the operating organisation's special-purpose electronic signature and has **not** been certified as secure
(section 25.1); for outsiders, verification is a technical integrity check.

The tutorial's AT-26 test (an outside person follows the 30-minute guide) has not been organised yet (V31).

```bash
npm ci && make web-check     # needs Node 22 and npm 11.6.2 (see BUILD.md)
make web-build               # builds in a one-shot Node container into the apps-static volume
```
`make web-build` needs Docker and a digest-pinned Node image. The digest was pinned on 22 Oct 2026 with `make pin-images`
on the team lead's machine (V35); the build ran on that machine on 22 Oct 2026 (V27). The portal compares against the anchor repository only when the
build has `VITE_ANCHOR_RAW_BASE` and `.env` has a matching `DXOS_ANCHOR_RAW_ORIGIN` (needs the real anchor repository,
V34); otherwise it says plainly that no comparison was made. Tag-based VPS deployment:
[docs/runbook-deploy.md](docs/runbook-deploy.md) (Vietnamese). The SDK for Layer-2 developers:
[sdk/js/README.md](sdk/js/README.md) (Vietnamese). Acceptance matrix AT-01..AT-28:
[docs/acceptance.md](docs/acceptance.md).

## Legal nature of the seal
Close translation of the team's agreed statement (the Vietnamese original in [README.md](README.md) is authoritative):

> A digital seal is a special-purpose electronic signature created by the operating organisation (Article 22(1)(a), Law on Electronic Transactions 2023). Within the organisation, the seal confirms that a document has been approved and has not been modified. The seal has **not** been certified as "secure", so it is **not** equivalent to a handwritten signature (Article 23(2)) and is **not** a digital signature. To use the seal in transactions with outside organisations or individuals with legal effect, the organisation must register for certification (Article 25(3)). For outsiders, the verification portal is a tool for **technical integrity checking**.

Mapping of mechanisms to articles, what is **not** achieved, and personal-data limits (Vietnamese):
[docs/legal-mapping.md](docs/legal-mapping.md). This is the team's technical interpretation, not legal advice.

## Quick start (development)
```bash
make dev-install
make check
```
See [BUILD.md](BUILD.md).

**Write a new app in 30 minutes without touching `core/`** (the guide is in Vietnamese): [docs/tutorial-app-30-phut.md](docs/tutorial-app-30-phut.md). It uses the runnable example [examples/so-muon-sach/](examples/so-muon-sach/); the checklist for an outside tester is [docs/at26-checklist.md](docs/at26-checklist.md).

## License
Apache License 2.0 (see [LICENSE](LICENSE)). Every source file carries an SPDX header, checked with `reuse lint`.

Third-party services run independently, are not distributed in this repository, and keep their own licenses. See [LICENSES-THIRD-PARTY.md](LICENSES-THIRD-PARTY.md).

The `trust-core` image installs pypdfium2 at build time; it bundles PDFium and third-party components, including software
from **The FreeType Project** (www.freetype.org) and software based in part on the work of the **Independent JPEG Group**.
Details (Vietnamese): [docs/evidence/pypdfium2-giay-phep.md](docs/evidence/pypdfium2-giay-phep.md).

---

## Status
- **v1.0.0 (M5): code frozen on 5 Dec 2026 for submission; only bug fixes from here on.** The submitted version is the annotated
  tag `v1.0.0`; it is not signed, so `ops/deploy.sh` accepts it only with `--allow-unsigned` (V42). New since 0.9.0: App C
  "Incoming documents" and an AI assistant kept within hard limits by the core (F9, F10), OCR for scanned PDFs, record lineage and a
  process certificate inside the proof bundle, issuer keys published on the organisation's domain, a public home page and a new look. Full list and upgrade notes: [CHANGELOG.md](CHANGELOG.md) (Vietnamese).
  **Run for real** on the dev-lite stack on a clean Ubuntu 24.04 machine (29 and 30 Nov 2026,
  `docs/progress/2026-11-29-dung-sach-va-do-giu-lai.md`): build from source, M1/M2 end-to-end tests 14/14, `make netcheck` 31/31, and the
  real-browser suite for App A (including personal-data detection, V39), App B, App C and the verification portal.
  **No real run on record yet:** deployment to the VPS with `ops/deploy.sh` and a signed tag (V29, V42), the Viewer in a container (V40),
  the admin page against a real Keycloak (V41), the restore drill (V43), `make demo-seed` (V44), a clean build by someone outside the
  team (V45) and a new app written in 30 minutes (V46).
- **v0.9.0 (M4): not tagged on its own; released as part of v1.0.0.** Four SHOULD items, covered by unit, integration and Vitest/jsdom
  tests; the real runs are tracked by V number:
  - **S1, personal-data detection in PDFs:** a detector for citizen ID numbers, phone numbers and bank account numbers on the
    text layer (heuristic; OCR for scanned pages since 27 Nov, see docs/ocr.md), an image-only redacted copy, and the original file released only to holders of `reveal_pii`;
    App A shows the number of findings and offers the redacted download. Real runs: V39 (Chromium, passed 30 Nov), V44 (demo data).
  - **S2, Viewer:** a service that shows a PDF page by page as watermarked images, RAM only, p16 profile only. The watermark is a
    **deterrent only**; it does not prevent screenshots. To run for real in a container: V40.
  - **S3, web admin page** `/ui/` on the admin host: health, ledger, app approval by two administrators, quarantined files. To run
    against a real Keycloak: V41.
  - **S4, operations:** `ops/deploy.sh` deploys only signed tags and rolls back by itself when the health check fails, unless the
    new tag adds a migration (then it stops and prints how to restore from the backup or fix forward; V42),
    encrypted backup and the AT-21 restore drill (V43). The Viewer is also released as an image pinned by digest, like `trust-core`.
  - PoF gaps: dependency pinning and licence scan (V37), architecture overview and docs site (V38, not enabled yet), `make demo-seed` (V44).
  **Breaking SDK change:** `client.download` became `client.downloadObject(sha256, variant)`; see [CHANGELOG.md](CHANGELOG.md).
  All the machine-bound and team-lead tasks (V37 to V44) and the decisions (the R rulings in section 14.6, Vietnamese) are in section 14 of
  `docs/progress/2026-10-21-tong-ket-tien-do.md`. Still open from v0.3.0: `ops/deploy.sh` on the VPS (V29), OpenTimestamps receipts (V32), AT-26 (V31).
- **v0.3.0 (M3):** the SDK, the App A and App B user interfaces, the Vue verification portal, tag-based deployment and the 30-minute
  tutorial. **Run on the dev stack (Docker Desktop, team lead's machine, 22 Oct 2026):** `make web-build`, the Playwright suite on
  real Chromium 10/10 (V27), the attack board 10/10 (V28) and AT-20 (V36); see `docs/progress/2026-10-22-web-live.md`.
- **v0.2.0 (M2) and v0.1.0 (M1):** the Tier-0 code (workflow, sealing, verification, installer). The M2 end-to-end tests passed
  13/13 on Docker Desktop (22 Oct, AT-20 skipped); the parts that need the VPS (AT-13, AT-18, AT-19, AT-20) have not been run.
