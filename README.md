# Conference Registration System

A command-line, blockchain-based conference registration system for DSAI 4202. It demonstrates RSA attendee identities, signed attendance certificates, SHA-256 linked blocks, proof-of-work, dynamic difficulty adjustment, organizer queries, duplicate prevention, rewards, validation, and JSON persistence.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Live Demonstration

Run the interactive application only:

```powershell
python app.py
```

The interactive menu lets attendees register and check in, lets the miner inspect and mine pending transactions, and lets the organizer run all required queries. Use option `1` in the Conference organizer menu after registration or check-in to confirm transactions and store them in a block. Use option `11` to mine a complete difficulty-adjustment interval and display the measured time and new difficulty. Use option `12` to inspect block links and transaction types, option `13` to demonstrate tamper detection, and option `14` to view mining/difficulty history. Use option `0` to exit.

When `app.py` starts, the user first selects a role:

```text
1. Attendee menu
2. Conference organizer menu
0. Exit
```

The **Attendee menu** contains only student actions: register an account, submit a session check-in, and view personal attendance history. The **Conference organizer menu** contains conference-side actions: mine pending transactions, inspect the pending pool, view attendees, run all organizer queries, and validate the blockchain. Selecting `0` inside either menu returns to role selection.

The live app loads three sample sessions from `sample_sessions.json`. An attendee can check in only when their attendee ID is on that session's approved list. Organizer option `3` displays the approved list and the current status of every listed attendee, then saves the result to `data/session_status.json`.

### Sample Conference Sessions

| Session ID | Session | Time | Approved attendee IDs |
| --- | --- | --- | --- |
| `AI101` | Blockchain Fundamentals | 09:00 | `A001`, `A002` |
| `AI102` | Digital Payment Security | 11:00 | `A002`, `A003` |
| `AI103` | Smart Contracts | 14:00 | `A001`, `A003` |

The lists intentionally differ. For example, `A001` can attend `AI101` and `AI103` but cannot attend `AI102`; `A002` can attend `AI101` and `AI102`; `A003` can attend `AI102` and `AI103`. The live presenter should register attendees in ID order if they want the sample IDs to match exactly.

The live app creates `data/blockchain.json`, `data/attendees.json`, `data/session_status.json`, `data/difficulty_history.json`, and `data/wallets/`. The blockchain and attendee files contain public keys only; private RSA keys are kept in individual wallet PEM files and are never included in transactions or blocks. When `app.py` starts again, it restores the saved blockchain, attendee wallets, and difficulty history, allowing previously registered attendees to continue checking in.

## PDF Requirement Coverage

| PDF requirement | Implementation and live evidence |
| --- | --- |
| Attendee registration | Attendee menu creates an RSA key pair, assigns an ID, saves the private key in `data/wallets/`, and queues a public-key registration transaction. |
| Session attendance recording | Attendee menu creates a certificate with attendee ID, session ID, and timestamp, signs it with RSA, and adds it to the pending pool. |
| Two required queries for a 1-2 student group | Organizer queries include sessions attended by a participant and participants attending a session. |
| Additional absent-participant query | Organizer option `8` computes registered attendees minus session attendees. |
| Additional registration-status query | Organizer option `7` reports registration and per-session attendance status. |
| Valid block mining | Organizer option `1` verifies pending signatures, rejects invalid/unregistered/duplicate records, adds a reward, and mines with leading-zero proof-of-work. |
| Blockchain integrity | Organizer option `10` validates hashes, previous-hash links, proof-of-work, and stored attendance signatures. Option `13` visibly demonstrates that changing an earlier block makes validation fail. |
| Dynamic difficulty bonus | Organizer option `11` mines a 10-block interval and reports elapsed time, expected time, old difficulty, new difficulty, and direction. Option `14` shows the full history. |
| Persistence bonus | Mining saves `data/blockchain.json`; registration saves `data/attendees.json`; session status saves `data/session_status.json`; difficulty history saves `data/difficulty_history.json`; private keys remain in `data/wallets/`; `app.py` restores these records on restart. |
| Mining rewards bonus | Each mined block includes a reward transaction for the miner. |
| Attendance statistics bonus | Organizer option `9` reports registrations, attendance records, unique sessions, and unique attendees. |

The 3-4 student-only minting requirement is also implemented even though this project is submitted as a 1-2 student group. It is exposed through the same organizer mining workflow for stronger grading evidence.

## Architecture

- `Wallet`: creates RSA key pairs, stores individual private-key PEM files, and signs attendance certificates. Private keys remain outside the blockchain.
- `Attendee`: registration data and the public key published on-chain.
- `Block`: canonical JSON hashing, nonce search, and proof-of-work.
- `Blockchain`: pending pool, signature checks, mining rewards, chain validation, dynamic difficulty, queries, and persistence.
- `AttendeeActor`: student-facing registration, check-in, and personal-history workflow.
- `MinerActor`: system-facing pending-pool inspection, signature verification, mining, and validation workflow.
- `OrganizerActor`: teacher-facing registered-attendee, attendance, status, and statistics queries.
- `app.py`: interactive live-demo CLI with attendee, miner, and organizer menus.
- `sample_sessions.json`: the three-session approved attendee registry used by the live app.

## Actors and Permissions

| Actor | Main responsibility | Allowed interactions |
| --- | --- | --- |
| Attendee (student) | Own identity and attendance | Register, create signed check-in certificates, view personal attendance history |
| Miner/system | Process transactions and protect the ledger | Inspect pending transactions, verify signatures, mine blocks, adjust difficulty, validate the chain |
| Organizer/teacher | Read conference records | View attendees, query attendance, check status, find absences, view statistics |

The actor classes are application roles, not separate blockchain nodes. They call the same `Blockchain` service, while the service remains the single owner of transaction validation and ledger mutation.

## End-to-End Workflows

### 1. Attendee Registration

**Input:** attendee name and email. An ID is generated automatically, for example `A001`.

**Processing:** `AttendeeActor.register()` validates a non-empty name and email format, checks email and ID uniqueness, asks `Wallet` to generate an RSA key pair, saves the private key to `wallets/A001.pem`, and creates a registration transaction.

**Transaction added to pending pool:**

```json
{
	"type": "registration",
	"attendee_id": "A001",
	"name": "Alice",
	"email": "alice@example.com",
	"public_key": "-----BEGIN RSA PUBLIC KEY-----...",
	"timestamp": "..."
}
```

The private key is never included in the transaction. `MinerActor.mine()` packages the pending registration into a proof-of-work block. After mining, `OrganizerActor.registered_attendees()` displays the on-chain record.

**Expected output:** `Registration transaction created and added to pending pool`, followed by a mined registration block and status `Registered`.

**Errors:** empty name, invalid email, duplicate email, duplicate attendee ID, invalid ID format, or an existing wallet key produce a clear `ValueError` and no accepted registration.

### 2. Session Check-in

**Input:** an attendee's session ID.

**Processing:** `AttendeeActor.check_in()` creates a certificate containing `attendee_id`, `session_id`, and a UTC timestamp. The attendee wallet signs the canonical JSON certificate with the private RSA key. The signed attendance transaction is added to the pending pool.

**Transaction added to pending pool:**

```json
{
	"type": "attendance",
	"attendee_id": "A001",
	"session_id": "AI101",
	"timestamp": "...",
	"signature": "..."
}
```

`MinerActor.verify_pending_attendance()` checks each signature against the public key stored in the registration transaction. `MinerActor.mine()` includes only valid attendance records in a new block. `Blockchain.validate()` checks the stored signature again when validating the complete chain.

**Expected output:** `Signed attendance certificate added to pending pool`, then a verification count such as `{'valid_attendance': 1, 'invalid_attendance': 0}`, followed by a mined attendance block.

**Errors:** an attendee cannot check in before registration is mined, an empty session ID is rejected, duplicate attendance for the same attendee and session is rejected, and a tampered certificate fails verification and is not mined.

The live app also checks the session roster before creating the attendance transaction. An unknown session or attendee absent from that session's approved list is rejected before signing. This is separate from cryptographic verification: the attendee must both be eligible for the session and possess the correct private key.

### 3. Organizer Queries

**Input:** an attendee ID or session ID, depending on the query.

**Processing:** `OrganizerActor` searches confirmed blockchain transactions and returns read-only results.

| Query | Input | Output |
| --- | --- | --- |
| Registered attendees | None | ID, name, email, public key, and `Registered` status |
| Sessions for participant | `attendee_id` | List of session IDs |
| Participants in session | `session_id` | List of attendee IDs |
| Registration status | `attendee_id` | `registered` or `not registered` |
| Attendee session status | `attendee_id` | Registration status plus `attended` or `not attended` for every approved session |
| Participants not in session | `session_id` | Registered IDs without an attendance record for that session |
| Attendance statistics | None | Registration count, attendance count, unique sessions, unique attendees |

**Expected output:** formatted lists and dictionaries suitable for command-line demonstration. Unknown IDs return an empty result or `not registered`; they do not modify the blockchain.

### 4. Miner/System Workflow

The miner workflow is: inspect pending pool, verify attendance signatures, discard invalid attendance transactions, add a reward transaction, mine by incrementing `nonce` until `hash.startswith("0" * difficulty)`, append the block, and validate the chain. Every 10 mined blocks, elapsed time from the block before the interval to the latest block is compared with the target interval of 10 seconds. Difficulty increases when mining is substantially faster and decreases when substantially slower, never below 1. The next block receives the adjusted difficulty so already-mined block hashes remain immutable. The live app's Conference organizer menu option `11` mines enough reward-only blocks to demonstrate this adjustment without requiring extra user transactions.

Before mining, `validate_pending_transactions()` classifies every pending transaction. Attendance is accepted only when the attendee exists in the confirmed registration registry, the signature verifies with the registered public key, and the `(attendee_id, session_id)` pair has not already been recorded. Invalid signatures, unregistered attendees, duplicate records, and unsupported transaction types are rejected and included in `last_mining_report`. Only accepted registrations and attendance records are packaged with the reward transaction. The report records accepted/rejected counts, rejection reasons, nonce attempts, mining seconds, difficulty, and reward details.

## Live Demonstration Sequence

The live app follows this presentation sequence:

1. Create three attendee actors and register them.
2. Show generated IDs and pending registration transactions.
3. Let the miner mine the registration block.
4. Save `data/attendees.json` and individual wallet files.
5. Submit three signed check-ins and show miner verification counts.
6. Attempt a tampered certificate and show `False` verification.
7. Mine the attendance block.
8. Run all organizer queries and display statistics.
9. Display session rosters and attended/not-attended statuses, then save `data/session_status.json`.
10. Validate the blockchain and save `data/blockchain.json`.

## Rubric coverage

The two required queries are `sessions_attended_by()` and `attendees_in_session()`. Additional queries are `registered_not_in_session()` and `registration_status()`. Difficulty is recalculated every 10 mined blocks using a 10-second target per block, with a minimum difficulty of 1. The live app prints the difficulty history and validation result.

Attendee registration is exposed through `register_attendee()`. It generates IDs such as `A001`, validates the name and email, rejects duplicate IDs/emails, saves the private key in `wallets/`, queues a registration transaction containing the public key, and supports `get_public_key()`, `list_attendees()`, and `save_attendees()`.

## Security notes

This is a teaching model, not production blockchain software. RSA keys are generated for demonstration, wallet PEM files are not encrypted, and the chain is local rather than distributed. Real systems need encrypted key storage, access control, consensus, replay protection, and operational key management.

## Five-slide presentation outline

1. **Goal and architecture**: attendee, wallet, pending pool, miner, blockchain.
2. **Identity and attendance**: RSA public/private keys and the signed certificate fields.
3. **Block and mining**: SHA-256 links, nonce search, reward transaction, and validation.
4. **Dynamic difficulty and queries**: adjustment interval, target time, and organizer queries.
5. **Live results**: run the app, show tamper rejection, query output, JSON files, and mining reports.

## Report outline

1. **Project overview**: objective and requirements implemented.
2. **System design**: wallet, transaction model, block structure, signature verification, and proof-of-work.
3. **Dynamic difficulty**: target interval, adjustment rule, lower bound, and observed history.
4. **Live demonstration evidence**: valid attendance, tampered attendance rejection, duplicate prevention, validation, persistence, and query output.
5. **Limitations and contributions**: educational scope, security limitations, and individual contribution.