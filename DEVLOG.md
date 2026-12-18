# Development log

What I did, why I did it, and what went wrong along the way.

## Stage 1: one rule, end to end

### 17 December 2026: project setup

I set up the repo with a Python 3.13 virtual environment and pinned versions of pySigma, the Kusto backend and sigma-cli. I chose 3.13 over 3.14 on purpose. The pins exist because newer versions clash, and a newer Python could pull in different dependencies and bring the clash back.

Raw logs from the lab go in `data/raw/`, which git ignores. They contain my subscription ID, hostnames and usernames, so they stay out of the repo until I scrub them.

I run the Kusto emulator in Docker so I can test KQL locally, for free, without touching Sentinel.

### 17 December 2026: getting Sysmon logs into Sentinel

My Azure lab VM already had Sysmon and Atomic Red Team installed, but I hadn't set up Sentinel. I created a Log Analytics workspace, turned on Sentinel and set a daily cap so a noisy log source can't run up a bill. Then I created a data collection rule to send the `Microsoft-Windows-Sysmon/Operational` log from the VM to the workspace.

**Problem: no events arrived.** Querying the `Event` table for Sysmon returned nothing. The VM had no extensions at all, which meant the Azure Monitor Agent had never installed, so nothing was being sent. I recreated the data collection rule with the VM running and linked to it. After that the agent installed, and the `Heartbeat` table and then Sysmon events started to appear.

**Problem: the wrong parser name.** I expected to query `imProcessCreate`, but in Sentinel the built-in ASIM parser is `_Im_ProcessCreate`. The `imProcessCreate` name only works if the workspace parsers are deployed separately. Locally, I still name the emulator table `imProcessCreate`, because that is the table the Sigma converter targets.

### 17 December 2026: running the attack

I chose T1059.001, PowerShell started with an encoded command. Attackers use it a lot, it shows up clearly in process creation logs, and it needs nothing beyond the process events the converter supports. I used Atomic Red Team test 17, because it starts a single `powershell.exe -e` process. The other encoded-command tests run many variations at once, so I'm keeping them for the unseen variants in Stage 2.

I exported the events from 15 minutes before to 15 minutes after the test, as CSV, by querying `_Im_ProcessCreate`. Exporting through the ASIM parser gives the same column names the converted rules use, so I didn't have to write my own Sysmon-to-ASIM field mapping and risk getting it wrong.

### 18 December 2026: loading the export into the emulator

The portal's CSV export needed cleaning before the emulator would accept it:

- The header starts with an invisible byte-order mark.
- Time columns are named like `TimeGenerated [UTC]` instead of `TimeGenerated`.
- Times are in the portal's display format, such as `17/12/2026, 21:15:07.423`, not ISO 8601.
- `DvcHostName` (empty) and `DvcHostname` (filled) both appear. I drop the empty one.
- Most columns are empty for Sysmon data.

`src/load.py` handles all of this and loads the result into the emulator. I also made it show the real error text when Kusto rejects a command, because the bare HTTP 400 it gave by default told me nothing.

### 18 December 2026: writing the baseline rule

I wrote the rule myself, as the human baseline. My main decisions:

- **Match PowerShell by path or by original file name.** `Image` catches `powershell.exe` and `pwsh.exe`. `OriginalFileName` catches a copy renamed to something harmless-looking, because Windows keeps the original name inside the file.
- **Match every spelling of the flag with one regex.** PowerShell accepts any shortened form of `-EncodedCommand`, and `-`, `/` and several dash characters. I started with a list of `contains` values, then switched to a regex to cover tabs and quotes too.
- **Require a space, tab or quote after the flag.** Without it, `-e` would also match `-ExecutionPolicy`, which is everywhere in normal PowerShell use.

**Problem: the rule wouldn't load.** My first draft had only the `detection` block. Sigma needs a `title`, and without a `logsource` the converter doesn't know which table to use. Then YAML indentation put `falsepositives` and `level` inside `detection`, where Sigma treats them as detection items, not metadata.

**Problem: `OriginalFileName` broke the converter.** pySigma-backend-kusto 1.0.1 maps `OriginalFileName` to both `TargetProcessFileOriginalName` and `TargetProcessFilename`, then rejects `TargetProcessFilename` because its own list of `imProcessCreate` columns leaves it out. My first fix mapped `OriginalFileName` to `TargetProcessFileOriginalName` only. That converted, but I then checked the data and found that column is empty for Sysmon events. The check could never match, even though the rule looked fine and the test passed.

The final fix runs in two steps around the `sentinel_asim` pipeline. Before it, `OriginalFileName` becomes `TargetProcessFileOriginalName`, which passes the column check. After it, that field is widened to search both columns. I checked it with a rule that matches on `OriginalFileName` alone, and it now finds the PowerShell process. This change applies to every rule the project converts, including the AI's, so both sides are treated the same.

The lesson for later stages: a rule that converts and runs can still contain a check that never fires. That is exactly the kind of failure this project is meant to measure.

### Result

The rule found the encoded PowerShell process and nothing else in the export, and the Stage 1 test passes.

Known gaps I'm leaving for now:

- PowerShell hosted inside another program never starts `powershell.exe`, so process creation logs can't see it.
- The regex also matches `-EncodedArguments`. It almost always appears alongside `-EncodedCommand`, so this is harmless.
- I can't measure false alarms until I have normal-activity logs in Stage 2.
