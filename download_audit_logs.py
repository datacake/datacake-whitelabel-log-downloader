#!/usr/bin/env python3
"""
DataCake Whitelabel Audit Log Downloader

This script fetches audit log entries from the DataCake GraphQL API
and exports them to an Excel file. It handles pagination automatically
and fetches one month of data.
"""

import requests
import json
import time
import argparse
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional
import pandas as pd


class DataCakeAuditLogDownloader:
    """Downloads audit log entries from DataCake GraphQL API."""
    
    API_URL = "https://api.datacake.co/graphql/"
    BATCH_SIZE = 20  # Max entries per request
    DELAY_SECONDS = 1  # Delay between requests
    
    def __init__(self, token: str, site_uuid: str):
        """
        Initialize the downloader.
        
        Args:
            token: DataCake API token
            site_uuid: Whitelabel site UUID
        """
        self.token = token
        self.site_uuid = site_uuid
        self.headers = {
            "Authorization": f"Token {token}",
            "Content-Type": "application/json"
        }
    
    def build_query(self, first: int = 20, after: Optional[str] = None) -> str:
        """
        Build the GraphQL query string.
        
        Args:
            first: Number of entries to fetch
            after: Cursor for pagination (after this cursor)
        
        Returns:
            GraphQL query string
        """
        # Build the arguments for auditLogEntries
        if after:
            query = f'''query GetWhiteLabelLog {{
  whitelabelSite(id: "{self.site_uuid}") {{
    id
    auditLogEntries(
      offset: 0
      first: {first}
      filter: {{ or: [] }}
      after: "{after}"
    ) {{
      pageInfo {{
        hasNextPage
        hasPreviousPage
        startCursor
        endCursor
      }}
      totalCount
      edges {{
        cursor
        node {{
          created
          id
          user {{
            id
            firstName
            lastName
            email
          }}
          action
          targetObjectId
          details
          targetContentType
        }}
      }}
    }}
  }}
}}'''
        else:
            query = f'''query GetWhiteLabelLog {{
  whitelabelSite(id: "{self.site_uuid}") {{
    id
    auditLogEntries(
      offset: 0
      first: {first}
      filter: {{ or: [] }}
    ) {{
      pageInfo {{
        hasNextPage
        hasPreviousPage
        startCursor
        endCursor
      }}
      totalCount
      edges {{
        cursor
        node {{
          created
          id
          user {{
            id
            firstName
            lastName
            email
          }}
          action
          targetObjectId
          details
          targetContentType
        }}
      }}
    }}
  }}
}}'''
        return query
    
    def fetch_batch(self, after: Optional[str] = None) -> Dict:
        """
        Fetch a batch of audit log entries.
        
        Args:
            after: Cursor to fetch entries after this point
        
        Returns:
            Response data dictionary
        """
        query = self.build_query(first=self.BATCH_SIZE, after=after)
        
        payload = {
            "query": query
        }
        
        try:
            response = requests.post(
                self.API_URL,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            
            data = response.json()
            
            if "errors" in data:
                raise Exception(f"GraphQL errors: {json.dumps(data['errors'], indent=2)}")
            
            return data.get("data", {})
        
        except requests.exceptions.RequestException as e:
            raise Exception(f"Request failed: {str(e)}")
    
    def parse_entry(self, edge: Dict) -> Dict:
        """
        Parse a single audit log entry from GraphQL response.
        
        Args:
            edge: Edge object from GraphQL response
        
        Returns:
            Flattened dictionary of the entry
        """
        node = edge.get("node", {})
        user = node.get("user", {})
        
        return {
            "id": node.get("id"),
            "created": node.get("created"),
            "action": node.get("action"),
            "targetObjectId": node.get("targetObjectId"),
            "targetContentType": node.get("targetContentType"),
            "details": node.get("details"),
            "userId": user.get("id"),
            "userFirstName": user.get("firstName"),
            "userLastName": user.get("lastName"),
            "userEmail": user.get("email"),
            "cursor": edge.get("cursor")
        }
    
    def fetch_all_entries(self, months: int = 1) -> List[Dict]:
        """
        Fetch all audit log entries for the specified number of months.
        
        Args:
            months: Number of months of data to fetch (default: 1)
        
        Returns:
            List of parsed audit log entries
        """
        all_entries = []
        after = None
        # Use UTC timezone to match API timestamps
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=30 * months)
        batch_number = 0
        
        print(f"Fetching audit log entries from the last {months} month(s)...")
        print(f"Cutoff date: {cutoff_date.isoformat()}")
        print("-" * 60)
        
        while True:
            batch_number += 1
            print(f"Fetching batch {batch_number}...", end=" ")
            
            try:
                data = self.fetch_batch(after=after)
                whitelabel_site = data.get("whitelabelSite", {})
                audit_log_entries = whitelabel_site.get("auditLogEntries", {})
                
                page_info = audit_log_entries.get("pageInfo", {})
                edges = audit_log_entries.get("edges", [])
                total_count = audit_log_entries.get("totalCount", 0)
                
                if batch_number == 1:
                    print(f"Total entries available: {total_count}")
                
                # Parse entries
                batch_entries = [self.parse_entry(edge) for edge in edges]
                
                if not batch_entries:
                    print("No more entries found.")
                    break
                
                # Check if we've reached the cutoff date
                oldest_entry_date = None
                for entry in batch_entries:
                    created_str = entry.get("created")
                    if created_str:
                        try:
                            entry_date = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                            if oldest_entry_date is None or entry_date < oldest_entry_date:
                                oldest_entry_date = entry_date
                        except ValueError:
                            pass
                
                all_entries.extend(batch_entries)
                print(f"Fetched {len(batch_entries)} entries (total: {len(all_entries)})")
                
                # Check if we should stop
                if oldest_entry_date and oldest_entry_date < cutoff_date:
                    print(f"\nReached cutoff date ({cutoff_date.isoformat()}).")
                    print(f"Oldest entry in this batch: {oldest_entry_date.isoformat()}")
                    break
                
                # Check if there are more pages
                has_next_page = page_info.get("hasNextPage", False)
                if not has_next_page:
                    print("\nNo more pages available.")
                    break
                
                # Get cursor for next page
                after = page_info.get("endCursor")
                if not after:
                    print("\nNo cursor available for next page.")
                    break
                
                # Delay before next request
                if has_next_page:
                    time.sleep(self.DELAY_SECONDS)
            
            except Exception as e:
                print(f"\nError fetching batch: {str(e)}")
                raise
        
        print("-" * 60)
        print(f"Total entries fetched: {len(all_entries)}")
        
        return all_entries
    
    def export_to_excel(self, entries: List[Dict], filename: Optional[str] = None) -> str:
        """
        Export entries to Excel file.
        
        Args:
            entries: List of audit log entries
            filename: Output filename (optional)
        
        Returns:
            Path to the created Excel file
        """
        if not entries:
            raise ValueError("No entries to export")
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"audit_logs_{self.site_uuid[:8]}_{timestamp}.xlsx"
        
        # Create DataFrame
        df = pd.DataFrame(entries)
        
        # Reorder columns for better readability
        column_order = [
            "created",
            "action",
            "userEmail",
            "userFirstName",
            "userLastName",
            "userId",
            "targetContentType",
            "targetObjectId",
            "details",
            "id",
            "cursor"
        ]
        
        # Only include columns that exist
        existing_columns = [col for col in column_order if col in df.columns]
        df = df[existing_columns]
        
        # Rename columns for better readability
        df.columns = df.columns.str.replace("user", "User ").str.replace("target", "Target ").str.title()
        
        # Write to Excel
        df.to_excel(filename, index=False, engine="openpyxl")
        
        print(f"\nExported {len(entries)} entries to: {filename}")
        
        return filename


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Download DataCake whitelabel audit logs and export to Excel"
    )
    parser.add_argument(
        "--token",
        required=True,
        help="DataCake API token"
    )
    parser.add_argument(
        "--site-uuid",
        required=True,
        help="Whitelabel site UUID"
    )
    parser.add_argument(
        "--months",
        type=int,
        default=1,
        help="Number of months of data to fetch (default: 1, max: 2)"
    )
    parser.add_argument(
        "--output",
        help="Output Excel filename (optional)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=20,
        help="Number of entries per batch (default: 20)"
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay between batches in seconds (default: 1.0)"
    )
    
    args = parser.parse_args()
    
    # Validate months limit
    if args.months > 2:
        print(f"✗ Error: Maximum of 2 months allowed. You requested {args.months} months.")
        return 1
    
    if args.months < 1:
        print(f"✗ Error: Must fetch at least 1 month. You requested {args.months} months.")
        return 1
    
    # Create downloader
    downloader = DataCakeAuditLogDownloader(
        token=args.token,
        site_uuid=args.site_uuid
    )
    
    # Override batch size and delay if provided
    downloader.BATCH_SIZE = args.batch_size
    downloader.DELAY_SECONDS = args.delay
    
    try:
        # Fetch all entries
        entries = downloader.fetch_all_entries(months=args.months)
        
        # Export to Excel
        output_file = downloader.export_to_excel(entries, filename=args.output)
        
        print(f"\n✓ Success! Data exported to: {output_file}")
        
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())

