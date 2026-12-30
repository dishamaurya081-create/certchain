"""CertChain: a tiny single-node blockchain for registering certificates.

Run:  python certchain.py          (interactive menu)
      python certchain.py demo     (shows tampering and its limits)
"""
import copy
import hashlib
import json
import sys
import time
from pathlib import Path

DIFFICULTY = 4                      # leading zeros a block hash must have
CHAIN_FILE = Path("chain.json")


def block_hash(block):
    """SHA-256 of every field except the stored hash itself."""
    body = {k: v for k, v in block.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def mine(index, data, prev_hash, timestamp=None):
    """Proof of work: try nonces until the hash meets the difficulty."""
    block = {
        "index": index,
        "timestamp": time.time() if timestamp is None else timestamp,
        "data": data,
        "prev_hash": prev_hash,
        "nonce": 0,
    }
    while not block_hash(block).startswith("0" * DIFFICULTY):
        block["nonce"] += 1
    block["hash"] = block_hash(block)
    return block


def new_chain():
    return [mine(0, "genesis", "0" * 64, timestamp=0)]


def add_certificate(chain, student, course, cert_id):
    if find_certificate(chain, cert_id):
        raise ValueError(f"Certificate ID {cert_id} already exists")
    data = {"student": student, "course": course, "cert_id": cert_id}
    chain.append(mine(len(chain), data, chain[-1]["hash"]))


def find_certificate(chain, cert_id):
    for block in chain[1:]:
        if block["data"]["cert_id"] == cert_id:
            return block
    return None


def validate(chain, trusted_head=None):
    """Return (ok, message). trusted_head is a last-block hash saved elsewhere."""
    if not chain or chain[0] != new_chain()[0]:
        return False, "Genesis block is wrong"
    for i, block in enumerate(chain):
        if block["index"] != i:
            return False, f"Block {i}: wrong index"
        if block["hash"] != block_hash(block):
            return False, f"Block {i}: contents changed"
        if not block["hash"].startswith("0" * DIFFICULTY):
            return False, f"Block {i}: no proof of work"
        if i and block["prev_hash"] != chain[i - 1]["hash"]:
            return False, f"Block {i}: broken link"
    if trusted_head and trusted_head not in (b["hash"] for b in chain):
        return False, "History was rewritten (saved hash not found)"
    return True, "Chain is valid"


def load():
    return json.loads(CHAIN_FILE.read_text()) if CHAIN_FILE.exists() else new_chain()


def save(chain):
    CHAIN_FILE.write_text(json.dumps(chain, indent=2))


def demo():
    chain = new_chain()
    add_certificate(chain, "Asha", "Python", "C001")
    add_certificate(chain, "Ravi", "SQL", "C002")
    saved_head = chain[-1]["hash"]
    print("1. Original:       ", validate(chain))

    forged = copy.deepcopy(chain)
    forged[1]["data"]["course"] = "Blockchain"
    print("2. Edit one block: ", validate(forged))

    for i in range(1, len(forged)):   # attacker re-mines everything after it
        forged[i] = mine(i, forged[i]["data"], forged[i - 1]["hash"])
    print("3. Re-mine chain:  ", validate(forged))
    print("4. With saved hash:", validate(forged, saved_head))


def menu():
    chain = load()
    ok, message = validate(chain)
    if not ok:
        sys.exit(f"Refusing to load: {message}")
    while True:
        choice = input("\n1 Add  2 Verify  3 Show chain  4 Exit: ").strip()
        if choice == "1":
            fields = [input(f"{label}: ").strip()
                      for label in ("Student", "Course", "Certificate ID")]
            if not all(fields):
                print("All fields are required")
                continue
            try:
                add_certificate(chain, *fields)
            except ValueError as error:
                print(error)
                continue
            save(chain)
            print("Added. Save this hash somewhere else:", chain[-1]["hash"])
        elif choice == "2":
            block = find_certificate(chain, input("Certificate ID: ").strip())
            print(block["data"] if block else "Not found")
        elif choice == "3":
            print(json.dumps(chain, indent=2))
        elif choice == "4":
            break


if __name__ == "__main__":
    demo() if sys.argv[1:] == ["demo"] else menu()
