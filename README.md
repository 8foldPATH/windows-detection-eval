# Windows Detection Eval

I am working on a project to flesh out my portfolio and learn and show desirable skills to advance my cybersecurity career. I want you to help me with this. Please be very explicit with your help, including such things as git commands. 

**Can AI write Windows threat detections that actually work?**

This project gives an AI agent a short threat summary, asks it to write a detection rule, then runs that rule against real attack logs to see what it catches and what it misses. My own hand-written rules go through the same tests as the human baseline. 

> **Status:** Stage 1 in progress. No results yet. They will go here, at the top, as soon as there are any.

## Why it exists

AI tools can write a detection rule in seconds. A rule can look right and still miss the attack, flood analysts with false alarms or use log fields that don't exist. This project measures how often that happens.

Microsoft's [CTI-REALM](https://arxiv.org/abs/2603.13517) benchmark asks a similar question for Linux, Kubernetes and Azure cloud. This project looks at Windows endpoints.

## What it does

1. Takes a one-page summary of an attack technique.
2. Has an AI agent write a [Sigma](https://github.com/SigmaHQ/sigma) rule for it.
3. Converts the rule to KQL, the query language used by Microsoft Sentinel.
4. Runs the query against attack logs and normal activity.
5. Scores the result and compares it with the human baseline.

Each rule is scored with fixed checks, not by another AI:

| Measure | Question it answers |
|---|---|
| Valid rule | Does it convert to KQL and run? |
| Invented fields | Does it use log fields that don't exist? |
| Catch rate | Does it detect attack variants the agent never saw? |
| False alarms | How often does it fire on normal activity, per host per day? |
| Cost | How many tokens and how much time did it take? |

## Project stages

| Stage | What happens | Done when |
|---|---|---|
| **1. One rule, end to end** | Run one attack test in the lab, export its logs, load them into a local KQL engine and run one of my own rules. No model is tested yet. | The rule finds the attack |
| **2. Human baseline** | Collect logs for 10 techniques, including unseen variants and normal activity. Score my own rules. | Every baseline rule has a score |
| **3. Single prompt** | Give a model the summary and the log schema, and ask for a rule in one attempt. | Its rules are scored the same way |
| **4. AI agent** | Let the agent look up the schema, test queries on practice logs and revise its rule before submitting. Compare three models, three runs each. | The results show whether the agent beats a single prompt and the baseline |
| **5. Automate and publish** | Test the rules and the scorer on every pull request. Write up the findings, including what failed. | The repo runs from a clean clone and the write-up is live |

## Keeping the test fair

- The baseline rules are frozen before the unseen attack variants are created.
- The agent can only query practice logs. It never sees the logs used for scoring.
- Attack variants are my own changes to public tests, because a model may have memorised the originals.
- Hostnames and usernames differ between practice and scoring logs, so a rule can't pass by matching the lab machine.

## Tools

| Job | Tool |
|---|---|
| Simulate attacks | [Atomic Red Team](https://github.com/redcanaryco/atomic-red-team) in an isolated Azure lab |
| Collect logs | Sysmon and Microsoft Sentinel |
| Convert Sigma to KQL | [pySigma](https://github.com/SigmaHQ/pySigma) with the [Kusto backend](https://github.com/AttackIQ/pySigma-backend-kusto) |
| Run KQL locally | [Kusto emulator](https://learn.microsoft.com/en-us/azure/data-explorer/kusto-emulator-overview) in Docker |
| Run and log the AI tests | [Inspect AI](https://inspect.aisi.org.uk/) from the UK AI Security Institute |

## Scope and limits

- Covers process, registry, file and network events. The Sigma converter doesn't currently handle LSASS access, remote threads, DNS or image loads with the Sentinel settings used here.
- Ten techniques is a small sample, so results will show patterns rather than prove which model is best.
- All logs come from a personal lab. No employer or client data is used.