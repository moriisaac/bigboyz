#!/usr/bin/env python3
"""
Log cleanup and archiving script
Run via cronjob: 0 2 * * * /path/to/cleanup_logs.py
"""
import os
import sys
import argparse
from datetime import datetime, timedelta, timezone

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server.services.log_manager import archive_logs, cleanup_old_logs, get_log_stats
from server.utils.database import init_db

def main():
    parser = argparse.ArgumentParser(description='Cleanup and archive logs')
    parser.add_argument('--archive-days', type=int, default=30, help='Archive logs older than N days')
    parser.add_argument('--delete-days', type=int, default=90, help='Delete archives older than N days')
    parser.add_argument('--archive-dir', default='archives', help='Archive directory')
    parser.add_argument('--cleanup-only', action='store_true', help='Only cleanup, do not archive')
    parser.add_argument('--stats', action='store_true', help='Show log statistics')
    
    args = parser.parse_args()
    
    # Initialize database
    init_db()
    
    if args.stats:
        stats = get_log_stats()
        print("Log Statistics:")
        print(f"  Total logs: {stats['total_logs']}")
        print(f"  Total predictions: {stats['total_predictions']}")
        print(f"  Oldest log: {stats['oldest_log_date']}")
        print(f"  Newest log: {stats['newest_log_date']}")
        return
    
    if args.cleanup_only:
        print("Cleaning up old logs...")
        result = cleanup_old_logs(days_to_keep=args.archive_days)
        print(f"Deleted {result['deleted_logs']} logs and {result['deleted_predictions']} predictions")
        print(f"Cutoff date: {result['cutoff_date']}")
    else:
        print("Archiving logs...")
        try:
            archive_logs(
                days_to_archive=args.archive_days,
                archive_dir=args.archive_dir,
                delete_after_days=args.delete_days
            )
            print(f"Logs archived successfully (older than {args.archive_days} days)")
            print(f"Archives older than {args.delete_days} days will be deleted")
        except Exception as e:
            print(f"Error archiving logs: {e}")
            sys.exit(1)

if __name__ == '__main__':
    main()





