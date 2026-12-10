# CricIntel

CricIntel is the Cricket Intelligence & Prediction System, a research project exploring how probability and statistics can help explain T20 cricket matches. The initial scope is historical men's Indian Premier League (IPL) matches.

## First research question

What is the probability that a chasing team wins when it needs 60 runs from 36 legal balls with five wickets remaining?

The first model will estimate that probability from comparable historical chases. I’ll report how many matches support the estimate and compare the baseline with logistic regression on later matches.

## Project status

CricIntel is in early development. The first milestone is to inspect Cricsheet match records and verify how deliveries affect the score, wickets, and legal-ball count.

## Local setup

From the project folder in Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe --version
```

## Data source

The project uses historical ball-by-ball data from [Cricsheet](https://cricsheet.org/), available under the [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/). The original IPL JSON archive is stored locally under `data/raw/`.

### Archive snapshot

This snapshot contains historical men's IPL ball-by-ball records from Cricsheet.

| Field | Value |
| --- | --- |
| Source archive | [Cricsheet men's IPL JSON ZIP](https://cricsheet.org/downloads/ipl_male_json.zip) |
| Local path | `data/raw/ipl_male_json.zip` |
| Retrieved | December 7, 2026 |
| Match JSON files | 1,243 |
| Observed match dates | April 18, 2008 to May 31, 2026 |
| Cricsheet JSON format version | `1.3.0` |
| License | [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/) |
| SHA-256 | `96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0b0b5f4c` |

The match count and date range describe the contents of this ZIP before any eligibility filtering. The SHA-256 checksum identifies the exact archive used by the project.