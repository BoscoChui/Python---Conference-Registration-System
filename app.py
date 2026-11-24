import json
from pathlib import Path

from conference_registration import AttendeeActor, Blockchain, MinerActor, OrganizerActor, Wallet


DATA_DIR = Path("data")
SESSION_FILE = Path("sample_sessions.json")


def load_session_configuration() -> tuple[dict[str, list[str]], dict[str, dict[str, str]]]:
    raw_sessions = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    rosters = {session_id: details["attendee_ids"] for session_id, details in raw_sessions.items()}
    details = {
        session_id: {"name": session["name"], "time": session["time"]}
        for session_id, session in raw_sessions.items()
    }
    return rosters, details


def load_saved_state(session_rosters: dict[str, list[str]]) -> tuple[Blockchain, dict[str, AttendeeActor]]:
    blockchain_path = DATA_DIR / "blockchain.json"
    if not blockchain_path.exists():
        return Blockchain(initial_difficulty=2, session_rosters=session_rosters), {}
    try:
        blockchain = Blockchain.load(blockchain_path, session_rosters=session_rosters)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Saved blockchain could not be loaded: {error}")
        print("Starting a new blockchain for this session.")
        return Blockchain(initial_difficulty=2, session_rosters=session_rosters), {}
    history_path = DATA_DIR / "difficulty_history.json"
    if history_path.exists():
        try:
            blockchain.difficulty_history = json.loads(history_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError) as error:
            print(f"Difficulty history could not be loaded: {error}")
    next_difficulty_path = DATA_DIR / "next_difficulty.json"
    if next_difficulty_path.exists():
        try:
            saved_difficulty = json.loads(next_difficulty_path.read_text(encoding="utf-8"))["next_difficulty"]
            blockchain.next_difficulty = max(1, int(saved_difficulty))
        except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
            print(f"Next difficulty could not be loaded: {error}")

    attendees: dict[str, AttendeeActor] = {}
    for registration in blockchain.list_attendees():
        wallet_path = DATA_DIR / "wallets" / f"{registration['attendee_id']}.pem"
        if not wallet_path.exists():
            print(f"Wallet missing for {registration['attendee_id']}; check-in is unavailable for that attendee.")
            continue
        wallet = Wallet()
        try:
            wallet.load_attendee_wallet(registration["attendee_id"], wallet_path)
        except (OSError, ValueError, IndexError) as error:
            print(f"Wallet for {registration['attendee_id']} could not be loaded: {error}")
            continue
        attendee = AttendeeActor(blockchain, wallet=wallet, wallet_directory=DATA_DIR / "wallets")
        attendee.attendee_id = registration["attendee_id"]
        attendees[registration["attendee_id"]] = attendee
    print(f"Loaded saved blockchain with {len(blockchain.chain)} blocks and {len(attendees)} attendee wallets.")
    return blockchain, attendees


# Main Menu
def print_role_menu() -> None:
    print(
        """
=== Conference Registration System ===
1. Attendee menu
2. Conference organizer menu
0. Exit
"""
    )


# Attendee Menu
def print_attendee_menu() -> None:
    print(
        """
=== Attendee Menu ===
1. Register attendee account
2. Submit session check-in
3. View personal attendance history
0. Back to role selection
"""
    )


# Conference Organizer Menu
def print_conference_menu() -> None:
    print(
        """
=== Conference Organizer Menu ===
1. Mine pending transactions
2. View pending transactions
3. View session attendee lists and statuses
4. View registered attendees
5. Query sessions for attendee
6. Query attendees in session
7. Query attendee status
8. Query attendees absent from session
9. View attendance statistics
10. Validate blockchain
11. Run dynamic difficulty demonstration
12. View blockchain blocks
13. Demonstrate tamper detection
14. View difficulty history
15. View attendee public key
0. Back to role selection
"""
    )


def register_attendee(blockchain: Blockchain, attendee_sessions: dict[str, AttendeeActor]) -> None:
    name = input("Enter attendee name: ")
    email = input("Enter attendee email: ")
    attendee = AttendeeActor(blockchain, wallet_directory=DATA_DIR / "wallets")
    try:
        result = attendee.register(name, email)
    except ValueError as error:
        print(f"Registration failed: {error}")
        return
    attendee_sessions[result["attendee_id"]] = attendee
    blockchain.save_attendees(DATA_DIR / "attendees.json")
    print(f"Registration successful. Attendee ID: {result['attendee_id']}")
    print(f"Private key wallet: {result['wallet_file']}")
    print("Registration transaction added to the pending pool.")


def mine_transactions(miner: MinerActor) -> None:
    pending_count = len(miner.pending_transactions())
    if pending_count == 0:
        print("No pending transactions to mine.")
        return
    print(f"Pending transactions: {pending_count}")
    print(f"Attendance verification: {miner.verify_pending_attendance()}")
    block = miner.mine()
    report = miner.mining_report() or {}
    print(f"Block {block.index} mined successfully.")
    print(f"Hash: {block.hash}")
    print(f"Nonce: {block.nonce}; difficulty: {block.difficulty}")
    print(f"Transactions submitted: {report.get('submitted_transactions', pending_count)}")
    print(f"Accepted transactions: {report.get('accepted_transactions', 0)}")
    print(f"Rejected transactions: {len(report.get('rejected_transactions', []))}")
    for rejected in report.get("rejected_transactions", []):
        print(f"Rejected: {rejected['reason']}")
    print(f"Mining time: {report.get('mining_seconds', 0):.6f} seconds")
    print(f"Mining reward: {report.get('reward')}")
    blockchain = miner.blockchain
    blockchain.save(DATA_DIR / "blockchain.json")
    blockchain.save_attendees(DATA_DIR / "attendees.json")
    blockchain.save_session_status(DATA_DIR / "session_status.json")
    blockchain.save_difficulty_history(DATA_DIR / "difficulty_history.json")
    blockchain.save_next_difficulty(DATA_DIR / "next_difficulty.json")
    print("Blockchain state saved to data/blockchain.json")


def run_difficulty_demo(blockchain: Blockchain, miner: MinerActor) -> None:
    interval = blockchain.ADJUSTMENT_INTERVAL
    completed_blocks = len(blockchain.chain) - 1
    remaining = interval - (completed_blocks % interval)
    if remaining == 0:
        remaining = interval
    starting_difficulty = blockchain.next_difficulty
    print(f"Mining {remaining} blocks to complete the next {interval}-block adjustment interval...")
    for _ in range(remaining):
        miner.mine()
    adjustment = next(
        (item for item in reversed(blockchain.difficulty_history) if "adjustment_at_block" in item),
        None,
    )
    print(f"Starting difficulty: {starting_difficulty}")
    if adjustment is None:
        print("No adjustment was reached.")
        return
    print(f"Measured blocks: {adjustment['blocks_measured']}")
    print(f"Elapsed time: {adjustment['elapsed_seconds']:.6f} seconds")
    print(f"Expected time: {adjustment['expected_seconds']:.6f} seconds")
    print(f"Difficulty {adjustment['direction']}: {adjustment['old']} -> {adjustment['new']}")
    print(f"Next block difficulty: {blockchain.next_difficulty}")
    blockchain.save(DATA_DIR / "blockchain.json")
    blockchain.save_difficulty_history(DATA_DIR / "difficulty_history.json")
    blockchain.save_next_difficulty(DATA_DIR / "next_difficulty.json")


def transaction_label(transaction: dict[str, object]) -> str:
    transaction_type = transaction.get("type")
    if transaction_type == "registration":
        return f"[Registration] {transaction.get('attendee_id')} {transaction.get('name')}"
    if transaction_type == "attendance":
        return f"[Attendance] {transaction.get('attendee_id')} attended {transaction.get('session_id')}"
    if transaction_type == "reward":
        return f"[Reward] {transaction.get('miner_id')} +{transaction.get('amount')}"
    return f"[{transaction_type}]"


def view_blockchain(blockchain: Blockchain) -> None:
    print(f"Blockchain contains {len(blockchain.chain)} blocks.")
    for block in blockchain.chain:
        title = "Genesis" if block.index == 0 else f"Block {block.index}"
        print(f"\n{title}")
        print(f"  hash: {block.hash[:16]}...")
        print(f"  previous: {block.previous_hash[:16]}...")
        print(f"  difficulty: {block.difficulty}; nonce: {block.nonce}")
        for transaction in block.transactions:
            print(f"  {transaction_label(transaction)}")
        if block.index < len(blockchain.chain) - 1:
            print("  |")
            print("  v")


def demonstrate_tamper_detection(blockchain: Blockchain) -> None:
    attendance = next(
        (transaction for block in blockchain.chain for transaction in block.transactions if transaction.get("type") == "attendance"),
        None,
    )
    if attendance is not None:
        print("Original Record")
        print(f"  Session ID: {attendance['session_id']}")
        print(f"  Verification: {'VALID' if blockchain.verify_attendance(attendance) else 'INVALID'}")
        tampered = dict(attendance, session_id=f"{attendance['session_id']}-MODIFIED")
        print("\nModify Session ID")
        print(f"  Session ID: {tampered['session_id']}")
        print(f"  Verification: {'VALID' if blockchain.verify_attendance(tampered) else 'INVALID'}")
        print("  Original signature does not match the modified certificate.")
    target_block = next((block for block in blockchain.chain if block.transactions), None)
    if target_block is None:
        print("Tamper demonstration unavailable: no transaction block has been mined yet.")
        return
    original_transaction = dict(target_block.transactions[0])
    target_block.transactions[0]["tampered"] = True
    valid_after_tampering, reason = blockchain.validate()
    print(f"\nChanged Block {target_block.index} without recomputing its hash.")
    print(f"Blockchain valid after tampering: {valid_after_tampering} ({reason})")
    target_block.transactions[0] = original_transaction
    restored_valid, restored_reason = blockchain.validate()
    print(f"Original data restored. Blockchain valid: {restored_valid} ({restored_reason})")


def show_difficulty_history(blockchain: Blockchain) -> None:
    if not blockchain.difficulty_history:
        print("No mining history yet.")
        return
    print("Difficulty History")
    for entry in blockchain.difficulty_history:
        if "adjustment_at_block" in entry:
            print(
                f"Adjustment at block {entry['adjustment_at_block']}: "
                f"{entry['old']} -> {entry['new']} ({entry['direction']}), "
                f"measured {entry['elapsed_seconds']:.6f}s, expected {entry['expected_seconds']:.6f}s"
            )
        else:
            print(
                f"Block {entry['block']}: difficulty={entry['difficulty']}, "
                f"attempts={entry['attempts']}, mining_time={entry['seconds']:.6f}s"
            )


def choose_session(session_details: dict[str, dict[str, str]]) -> str:
    print("Available Sessions")
    session_ids = list(session_details)
    for index, session_id in enumerate(session_ids, start=1):
        details = session_details[session_id]
        print(f"{index}. {session_id} - {details['name']} ({details['time']})")
    selection = input("Choose session number or enter session ID: ").strip()
    if selection.isdigit() and 1 <= int(selection) <= len(session_ids):
        return session_ids[int(selection) - 1]
    return selection


def attendee_check_in(blockchain: Blockchain, attendee_sessions: dict[str, AttendeeActor], session_details: dict[str, dict[str, str]]) -> None:
    attendee_id = input("Enter attendee ID: ").strip()
    session_id = choose_session(session_details)
    attendee = attendee_sessions.get(attendee_id)
    if attendee is None:
        print("Check-in failed: attendee wallet is not loaded in this session.")
        print("Register the attendee through this application before checking in.")
        return
    try:
        result = attendee.check_in(session_id)
    except ValueError as error:
        print(error)
        return
    print(result["message"])
    print("Attendance transaction is waiting for miner verification and mining.")


def view_history(attendee_sessions: dict[str, AttendeeActor]) -> None:
    attendee_id = input("Enter attendee ID: ").strip()
    attendee = attendee_sessions.get(attendee_id)
    if attendee is None:
        print("No active attendee wallet found for that ID.")
        return
    print(f"{attendee_id} attendance history: {attendee.attendance_history()}")


def show_session_lists(blockchain: Blockchain, organizer: OrganizerActor, session_details: dict[str, dict[str, str]]) -> None:
    for session_id, details in session_details.items():
        print(f"{session_id} | {details['name']} | {details['time']}")
        print("Approved attendees:", organizer.session_roster(session_id))
        print("Status:", organizer.session_attendance_status(session_id))
    blockchain.save_session_status(DATA_DIR / "session_status.json")
    print("Session status saved to data/session_status.json")


def organizer_queries(blockchain: Blockchain, organizer: OrganizerActor, choice: str, session_details: dict[str, dict[str, str]]) -> None:
    if choice == "3":
        show_session_lists(blockchain, organizer, session_details)
    elif choice == "4":
        for attendee in organizer.registered_attendees():
            print(f"{attendee['attendee_id']} | {attendee['name']} | {attendee['email']} | {attendee['status']}")
    elif choice == "5":
        attendee_id = input("Enter attendee ID: ").strip()
        print("Sessions:", organizer.sessions_for_participant(attendee_id))
    elif choice == "6":
        session_id = input("Enter session ID: ").strip()
        print("Attendees:", organizer.participants_in_session(session_id))
    elif choice == "7":
        attendee_id = input("Enter attendee ID: ").strip()
        print("Attendee status:", organizer.attendee_session_status(attendee_id))
    elif choice == "8":
        session_id = input("Enter session ID: ").strip()
        print("Attendees absent:", organizer.participants_not_in_session(session_id))
    elif choice == "9":
        statistics = organizer.attendance_statistics()
        print("Attendance statistics:")
        print(f"  Total registrations: {statistics['total_registrations']}")
        print(f"  Total attendance records: {statistics['total_attendance_records']}")
        for session_id, session in statistics["per_session"].items():
            print(
                f"  Session {session_id}: Registered={session['registered']}, "
                f"Attended={session['attended']}, Absent={session['absent']}, "
                f"Attendance Rate={session['attendance_rate']:.2f}%"
            )
    elif choice == "15":
        attendee_id = input("Enter attendee ID: ").strip()
        public_key = organizer.get_public_key(attendee_id)
        print(f"Public key for {attendee_id}:" if public_key else f"No registered public key found for {attendee_id}")
        if public_key:
            print(public_key)


def attendee_menu(blockchain: Blockchain, attendee_sessions: dict[str, AttendeeActor], session_details: dict[str, dict[str, str]]) -> None:
    while True:
        print_attendee_menu()
        choice = input("Attendee option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            register_attendee(blockchain, attendee_sessions)
        elif choice == "2":
            attendee_check_in(blockchain, attendee_sessions, session_details)
        elif choice == "3":
            view_history(attendee_sessions)
        else:
            print("Invalid option. Please choose a number from the menu.")


def conference_menu(blockchain: Blockchain, miner: MinerActor, organizer: OrganizerActor, session_details: dict[str, dict[str, str]]) -> None:
    while True:
        print_conference_menu()
        choice = input("Conference option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            mine_transactions(miner)
        elif choice == "2":
            pending = miner.pending_transactions()
            print(f"Pending transactions: {len(pending)}")
            for transaction in pending:
                print(transaction)
        elif choice in {"3", "4", "5", "6", "7", "8", "9", "15"}:
            organizer_queries(blockchain, organizer, choice, session_details)
        elif choice == "10":
            valid, reason = miner.validate_chain()
            print(f"Blockchain valid: {valid} ({reason})")
        elif choice == "11":
            run_difficulty_demo(blockchain, miner)
        elif choice == "12":
            view_blockchain(blockchain)
        elif choice == "13":
            demonstrate_tamper_detection(blockchain)
        elif choice == "14":
            show_difficulty_history(blockchain)
        elif choice == "15":
            organizer_queries(blockchain, organizer, choice, session_details)
        else:
            print("Invalid option. Please choose a number from the menu.")


def main() -> None:
    session_rosters, session_details = load_session_configuration()
    blockchain, attendee_sessions = load_saved_state(session_rosters)
    miner = MinerActor(blockchain, "interactive-miner")
    organizer = OrganizerActor(blockchain)

    while True:
        print_role_menu()
        role = input("Select a user role: ").strip()
        if role == "0":
            print("Goodbye.")
            return
        if role == "1":
            attendee_menu(blockchain, attendee_sessions, session_details)
        elif role == "2":
            conference_menu(blockchain, miner, organizer, session_details)
        else:
            print("Invalid role. Choose Attendee, Conference organizer, or Exit.")


if __name__ == "__main__":
    main()