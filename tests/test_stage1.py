from pathlib import Path

from load import load
from run_rule import run

ROOT = Path(__file__).parent.parent
LOGS = ROOT / "data/raw/t1059_001.csv"
RULE = ROOT / "baseline_rules/t1059_001_encoded_powershell.yml"

# Start of the Base64 payload used by Atomic Red Team test T1059.001-17.
ATTACK_MARKER = "JgAgACgAZwBjAG0A"


def test_baseline_rule_finds_encoded_powershell():
    load(LOGS, "imProcessCreate")
    hits = run(RULE)
    attack_hits = [
        h for h in hits
        if h["TargetProcessName"].lower().endswith("\\powershell.exe")
        and ATTACK_MARKER in h["TargetProcessCommandLine"]
    ]
    assert attack_hits, f"Rule missed the attack ({len(hits)} other hits)"
