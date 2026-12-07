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