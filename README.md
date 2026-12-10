# CivicPulse — VUVL Service Analytics

CivicPulse is a Python pipeline and dashboard for analyzing electricity service dockets for Vidarbha Urja Vitaran Limited (VUVL). 
It is intended to measure restoration performance by subdivision and urban/rural area, while distinguishing feeder events and excluding planned-shutdown dockets from performance figures.

This matters because VUVL needs evidence about where rural restoration times miss the regulator’s standard, and how performance compares with urban areas.

<!-- verify: repository name, implemented features, and pipeline command -->

## Features

- Load monthly docket files and record how many rows were read, loaded, or set aside.
- Check docket structure and values, keeping failed rows with reason codes.
- Organize accepted data with DuckDB and Parquet.
- Measure docket and feeder-event restoration performance against urban and rural standards.
- Exclude out-of-scope complaints and planned-shutdown dockets from performance measures.
- Provide a dashboard and reports whose figures can be reproduced with queries.

<!-- verify: which features are implemented in this repository -->

## Installation & Prerequisites

You need Python 3.11 or newer and Git. Docker is needed to run the containerized version. 
The BRD specifies DuckDB over Parquet; it allows the team to choose supporting libraries for data handling and validation.

<!-- verify: final dependency choices and supported operating systems -->

Clone the repository and create a virtual environment.

**Windows PowerShell**

```powershell
git clone https://github.com/irfanmohammed004/Vidarbha-Urja-Vitaran-Limited
cd REPOSITORY
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
