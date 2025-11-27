#!/usr/bin/env python3
"""
Slack Daily Archiver using slackdump

This script archives all Slack conversations from today using slackdump tool.
Includes checkpoint mechanism to handle API rate limits and resume from where it left off.
"""

import os
import sys
import json
import subprocess
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
import argparse


class SlackArchiver:
    def __init__(self, workspace: str, output_dir: str = "archives"):
        self.workspace = workspace
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Setup logging
        log_file = self.output_dir / "archiver.log"
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
        
        # Checkpoint file to track progress
        self.checkpoint_file = self.output_dir / "checkpoint.json"
        self.checkpoint = self._load_checkpoint()

    def _load_checkpoint(self) -> Dict:
        """Load checkpoint data from file"""
        if self.checkpoint_file.exists():
            try:
                with open(self.checkpoint_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.warning(f"Failed to load checkpoint: {e}")
        return {"last_successful_date": None, "processed_channels": []}

    def _save_checkpoint(self):
        """Save checkpoint data to file"""
        try:
            with open(self.checkpoint_file, 'w') as f:
                json.dump(self.checkpoint, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {e}")

    def _run_slackdump_command(self, args: List[str], retries: int = 3) -> subprocess.CompletedProcess:
        """Run slackdump command with retry logic"""
        cmd = ["slackdump"] + args
        
        for attempt in range(retries):
            try:
                self.logger.info(f"Running: {' '.join(cmd)} (attempt {attempt + 1})")
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=300  # 5 minute timeout
                )
                
                if result.returncode == 0:
                    return result
                else:
                    self.logger.warning(f"Command failed (attempt {attempt + 1}): {result.stderr}")
                    if "rate limit" in result.stderr.lower() or "too many requests" in result.stderr.lower():
                        self.logger.info("Rate limit detected, waiting 60 seconds...")
                        import time
                        time.sleep(60)
                    elif attempt == retries - 1:
                        raise subprocess.CalledProcessError(result.returncode, cmd, result.stdout, result.stderr)
                        
            except subprocess.TimeoutExpired:
                self.logger.warning(f"Command timeout (attempt {attempt + 1})")
                if attempt == retries - 1:
                    raise
            except Exception as e:
                self.logger.error(f"Unexpected error (attempt {attempt + 1}): {e}")
                if attempt == retries - 1:
                    raise

    def get_channels(self) -> List[Dict]:
        """Get list of all channels in workspace"""
        try:
            result = self._run_slackdump_command(["-w", self.workspace, "list", "channels"])
            # Parse the output to extract channel information
            channels = []
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    # Basic parsing - may need adjustment based on actual output format
                    parts = line.split()
                    if len(parts) >= 2:
                        channels.append({
                            "id": parts[0],
                            "name": parts[1] if len(parts) > 1 else parts[0]
                        })
            return channels
        except Exception as e:
            self.logger.error(f"Failed to get channels: {e}")
            return []

    def archive_channel(self, channel_id: str, channel_name: str, date: str) -> bool:
        """Archive a specific channel for a given date"""
        try:
            # Calculate date range for today
            target_date = datetime.strptime(date, "%Y-%m-%d")
            start_time = target_date.strftime("%Y-%m-%d")
            end_time = (target_date + timedelta(days=1)).strftime("%Y-%m-%d")
            
            # Output file path
            output_file = self.output_dir / f"{date}_{channel_name}_{channel_id}.zip"
            
            # Skip if already processed and file exists
            if channel_id in self.checkpoint.get("processed_channels", []) and output_file.exists():
                self.logger.info(f"Skipping {channel_name} - already processed")
                return True
            
            # Run slackdump for specific channel and date range
            args = [
                "-w", self.workspace,
                "dump",
                "-o", str(output_file),
                "-oldest", start_time,
                "-latest", end_time,
                channel_id
            ]
            
            result = self._run_slackdump_command(args)
            
            if result.returncode == 0:
                self.logger.info(f"Successfully archived {channel_name} to {output_file}")
                # Update checkpoint
                if channel_id not in self.checkpoint.get("processed_channels", []):
                    self.checkpoint.setdefault("processed_channels", []).append(channel_id)
                    self._save_checkpoint()
                return True
            else:
                self.logger.error(f"Failed to archive {channel_name}: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error archiving {channel_name}: {e}")
            return False

    def archive_today(self, target_date: Optional[str] = None) -> bool:
        """Archive all conversations from today (or specified date)"""
        if target_date is None:
            target_date = datetime.now().strftime("%Y-%m-%d")
        
        self.logger.info(f"Starting archive for date: {target_date}")
        
        # Check if we already completed this date
        if self.checkpoint.get("last_successful_date") == target_date:
            self.logger.info(f"Date {target_date} already completed successfully")
            return True
        
        # Reset processed channels for new date
        if self.checkpoint.get("last_successful_date") != target_date:
            self.checkpoint["processed_channels"] = []
            self._save_checkpoint()
        
        # Get all channels
        channels = self.get_channels()
        if not channels:
            self.logger.error("No channels found or failed to retrieve channels")
            return False
        
        self.logger.info(f"Found {len(channels)} channels to process")
        
        # Archive each channel
        success_count = 0
        for channel in channels:
            try:
                if self.archive_channel(channel["id"], channel["name"], target_date):
                    success_count += 1
                else:
                    self.logger.warning(f"Failed to archive channel {channel['name']}")
            except Exception as e:
                self.logger.error(f"Error processing channel {channel['name']}: {e}")
        
        # Mark date as completed if all channels processed
        if success_count == len(channels):
            self.checkpoint["last_successful_date"] = target_date
            self._save_checkpoint()
            self.logger.info(f"Successfully completed archive for {target_date}")
            return True
        else:
            self.logger.warning(f"Partially completed: {success_count}/{len(channels)} channels archived")
            return False

    def cleanup_old_archives(self, days_to_keep: int = 30):
        """Remove archive files older than specified days"""
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        
        for file_path in self.output_dir.glob("*.zip"):
            if file_path.stat().st_mtime < cutoff_date.timestamp():
                try:
                    file_path.unlink()
                    self.logger.info(f"Removed old archive: {file_path}")
                except Exception as e:
                    self.logger.error(f"Failed to remove {file_path}: {e}")


def main():
    parser = argparse.ArgumentParser(description="Archive Slack conversations using slackdump")
    parser.add_argument("workspace", help="Slack workspace name")
    parser.add_argument("-d", "--date", help="Date to archive (YYYY-MM-DD, defaults to today)")
    parser.add_argument("-o", "--output", default="archives", help="Output directory")
    parser.add_argument("--cleanup", type=int, help="Remove archives older than N days")
    
    args = parser.parse_args()
    
    # Check if slackdump is installed
    try:
        subprocess.run(["slackdump", "--help"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Error: slackdump not found. Please install it first:")
        print("  macOS: brew install slackdump")
        print("  Other: Download from https://github.com/rusq/slackdump/releases")
        sys.exit(1)
    
    archiver = SlackArchiver(args.workspace, args.output)
    
    # Cleanup old archives if requested
    if args.cleanup:
        archiver.cleanup_old_archives(args.cleanup)
    
    # Archive the specified date
    success = archiver.archive_today(args.date)
    
    if success:
        print(f"Archive completed successfully for {args.date or 'today'}")
        sys.exit(0)
    else:
        print(f"Archive completed with errors for {args.date or 'today'}")
        sys.exit(1)


if __name__ == "__main__":
    main()