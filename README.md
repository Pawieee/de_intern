Referral Fraud Detection & Data Processing Pipeline
===================================================

Overview
--------

This repository contains an automated Python data pipeline that processes user referral and transaction logs. The script merges multiple relational datasets, standardizes timestamps and strings, and applies specific business logic to detect potential fraud (validating whether a referral reward should be granted). Finally, it exports a clean, denormalized CSV report and generates a comprehensive Excel Data Dictionary.

Directory Structure
-------------------
```
.
├── main.py                             # The core Python script containing the data profiling, ETL, and business logic
├── Dockerfile                          # Docker configuration for containerizing the application
├── .dockerignore                       # Specifies files to exclude from the Docker build (e.g., .venv)
├── requirements.txt                    # Python dependencies (generated via uv)
├── reports/                            # Directory for both the csv ouput and generated data profiling in html format 
├── datasets/                           # Directory for datasets
├── pyproject.toml                      # Contains packages for uv package manager
├── uv.lock                             # Package versions for uv package manager
├── business_logic_report.csv           # Output: Final generated logic report
└── Business_Logic_Data_Dictionary.xlsx # Output: Generated data dictionary
```
How to Run
----------

### Option A: Running Locally (Using uv)

This project uses uv as its fast Python package manager.

**1\. Install Dependencies**

Ensure you have uv installed, then synchronize or add your dependencies (if you haven't already):

```bash
 uv venv && uv init
```
**2\. Execute the Script**

Run the script directly through uv. The output files will be generated directly inside your local ./datasets folder.
```bash
uv run main.py   `
```
### Option B: Running via Docker

Dockerizing the script ensures it runs in an isolated, consistent environment regardless of your host OS.

**1\. Build the Docker Image**

Run this command in the root directory (where the Dockerfile is located) to build the image:
```bash
docker build -t data-profiler .
```

**2\. Run the Container**

Because the script reads from and writes to the ./datasets directory, you **must** mount the local directory to the container. This ensures the output files are saved to the local machine rather than being deleted when the container stops.

```bash
docker run --rm -v "$(pwd)/datasets:/app/reports" data-profiler   `
```

_Note: The --rm flag automatically cleans up the container instance after the script finishes executing._
