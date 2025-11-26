# DataCake Whitelabel Audit Log Downloader

A Python script to download audit log entries from the DataCake GraphQL API and export them to Excel.

## Features

- Fetches audit log entries with automatic pagination
- Handles cursor-based pagination efficiently
- Fetches data for a specified number of months (default: 1 month)
- Adds configurable delays between requests to avoid rate limiting
- Exports data to Excel with formatted columns
- Progress tracking during download

## Installation

1. Install Python 3.7 or higher

2. Create and activate a virtual environment:

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate

# On Windows:
# venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

**Note:** Remember to activate the virtual environment (`source venv/bin/activate`) before running the script each time you open a new terminal.

## Usage

### Basic Usage

```bash
python download_audit_logs.py --token YOUR_API_TOKEN --site-uuid YOUR_SITE_UUID
```

### Advanced Usage

```bash
python download_audit_logs.py \
  --token YOUR_API_TOKEN \
  --site-uuid YOUR_SITE_UUID \
  --months 2 \
  --output my_audit_logs.xlsx \
  --batch-size 20 \
  --delay 1.5
```

### Arguments

- `--token` (required): Your DataCake API token
- `--site-uuid` (required): The whitelabel site UUID
- `--months` (optional): Number of months of data to fetch (default: 1, max: 2)
- `--output` (optional): Output Excel filename (default: auto-generated)
- `--batch-size` (optional): Number of entries per batch (default: 20, max recommended: 20)
- `--delay` (optional): Delay between batches in seconds (default: 1.0)

## Example

```bash
python download_audit_logs.py \
  --token "YOUR_API_TOKEN" \
  --site-uuid "YOUR_SITE_UUID" \
  --months 1 \
  --output "audit_logs_2025.xlsx"
```

## Output

The script generates an Excel file with the following columns:

- Created (timestamp)
- Action
- User Email
- User First Name
- User Last Name
- User Id
- Target Content Type
- Target Object Id
- Details
- Id
- Cursor

## How It Works

1. The script makes GraphQL requests to the DataCake API
2. It uses cursor-based pagination to fetch entries in batches
3. Between each batch, it waits for a specified delay (default: 1 second)
4. It continues fetching until:
   - It has collected entries from the specified number of months, OR
   - There are no more pages available
5. All entries are then exported to an Excel file

## Authentication

The script uses HTTP header authentication:
```
Authorization: Token YOUR_TOKEN_HERE
```

Make sure your API token has the necessary permissions to access whitelabel site audit logs.

