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
import time

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

# Global variable to store slackdump path
SLACKDUMP_PATH = "slackdump"


class SlackArchiver:
    def __init__(self, workspace: str = None, output_dir: str = "archives", auth_method: str = "env", channels_filter: List[str] = None):
        # Use environment variable if workspace not provided
        self.workspace = workspace or os.getenv("SLACK_WORKSPACE")
        if not self.workspace:
            raise ValueError("Workspace must be provided either as parameter or SLACK_WORKSPACE environment variable")
        
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.auth_method = auth_method
        
        # Setup logging first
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
        
        # Parse channel filter after logger is set up
        self.channels_filter = channels_filter or self._parse_channels_from_env()
        
        # Setup authentication after logger
        self._setup_authentication()
        
        # Checkpoint file to track progress
        self.checkpoint_file = self.output_dir / "checkpoint.json"
        self.checkpoint = self._load_checkpoint()

    def _parse_channels_from_env(self) -> List[str]:
        """Parse channels from environment variables (comma-separated)"""
        channels_env = os.getenv("SLACK_CHANNELS", "")
        if not channels_env.strip():
            return None  # Archive all channels
        
        # Split by comma and clean up
        channels = [ch.strip() for ch in channels_env.split(',') if ch.strip()]
        
        self.logger.info(f"Channel filter from environment: {channels}")
        return channels

    def _setup_authentication(self):
        """Setup Slack authentication for slackdump"""
        if self.auth_method == "env":
            # Check for required environment variables
            slack_token = os.getenv("SLACK_TOKEN")
            slack_cookie = os.getenv("SLACK_COOKIE")
            
            if not slack_token and not slack_cookie:
                self.logger.error("No Slack authentication found. Set SLACK_TOKEN or SLACK_COOKIE environment variable")
                raise ValueError("Missing Slack authentication")
            
            if slack_token:
                self.logger.info("Using SLACK_TOKEN for authentication")
            elif slack_cookie:
                self.logger.info("Using SLACK_COOKIE for authentication")
        
        elif self.auth_method == "browser":
            # Use browser-based authentication (requires manual login)
            self.logger.info("Using browser-based authentication")
        
        else:
            raise ValueError(f"Unknown authentication method: {self.auth_method}")

    def _check_auth_status(self) -> bool:
        """Check if authentication is working"""
        try:
            result = self._run_slackdump_command(["list", "channels", "-q", "-b"])
            return result.returncode == 0
        except Exception as e:
            self.logger.error(f"Auth check failed: {e}")
            return False

    def _perform_auth(self) -> bool:
        """Perform authentication with Slack"""
        try:
            if self.auth_method == "browser":
                # For browser auth, we need to run the auth command interactively
                self.logger.info("Starting browser-based authentication...")
                global SLACKDUMP_PATH
                result = subprocess.run(
                    [SLACKDUMP_PATH, "workspace", "add", self.workspace],
                    timeout=300
                )
                return result.returncode == 0
            else:
                # For token/cookie auth, test if it's working
                return self._check_auth_status()
        except Exception as e:
            self.logger.error(f"Authentication failed: {e}")
            return False

    def _load_checkpoint(self) -> Dict:
        """Load checkpoint data from file"""
        if self.checkpoint_file.exists():
            try:
                with open(self.checkpoint_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.warning(f"Failed to load checkpoint: {e}")
        return {
            "last_successful_date": None, 
            "processed_channels": [],
            "failed_channels": [],
            "rate_limit_reset_time": None,
            "total_api_calls": 0,
            "session_start_time": datetime.now().isoformat()
        }

    def _save_checkpoint(self):
        """Save checkpoint data to file"""
        try:
            with open(self.checkpoint_file, 'w') as f:
                json.dump(self.checkpoint, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {e}")

    def _handle_rate_limit(self, error_msg: str) -> int:
        """Handle rate limit and return wait time in seconds"""
        # Try to extract wait time from error message
        import re
        wait_match = re.search(r'retry.*?(\d+).*?second', error_msg.lower())
        if wait_match:
            wait_time = int(wait_match.group(1))
        else:
            wait_time = 60  # Default wait time
        
        # Store rate limit info in checkpoint
        self.checkpoint["rate_limit_reset_time"] = (datetime.now() + timedelta(seconds=wait_time)).isoformat()
        self._save_checkpoint()
        
        self.logger.info(f"Rate limit detected, waiting {wait_time} seconds until {self.checkpoint['rate_limit_reset_time']}")
        return wait_time

    def _run_slackdump_command(self, args: List[str], retries: int = 3) -> subprocess.CompletedProcess:
        """Run slackdump command with enhanced retry logic and rate limit handling"""
        global SLACKDUMP_PATH
        cmd = [SLACKDUMP_PATH] + args
        
        # Check if we're still in a rate limit period
        if self.checkpoint.get("rate_limit_reset_time"):
            reset_time = datetime.fromisoformat(self.checkpoint["rate_limit_reset_time"])
            if datetime.now() < reset_time:
                wait_seconds = int((reset_time - datetime.now()).total_seconds())
                self.logger.info(f"Still in rate limit period, waiting {wait_seconds} more seconds...")
                time.sleep(wait_seconds)
        
        for attempt in range(retries):
            try:
                self.logger.info(f"Running: {' '.join(cmd)} (attempt {attempt + 1})")
                
                # Increment API call counter
                self.checkpoint["total_api_calls"] = self.checkpoint.get("total_api_calls", 0) + 1
                
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=300  # 5 minute timeout
                )
                
                if result.returncode == 0:
                    # Clear rate limit status on success
                    self.checkpoint["rate_limit_reset_time"] = None
                    self._save_checkpoint()
                    return result
                else:
                    self.logger.warning(f"Command failed (attempt {attempt + 1}): {result.stderr}")
                    
                    if "rate limit" in result.stderr.lower() or "too many requests" in result.stderr.lower():
                        wait_time = self._handle_rate_limit(result.stderr)
                        if attempt < retries - 1:  # Don't wait on last attempt
                            time.sleep(wait_time)
                    elif "authentication" in result.stderr.lower() or "unauthorized" in result.stderr.lower():
                        self.logger.error("Authentication error detected. Please check your credentials.")
                        if not self._perform_auth():
                            raise subprocess.CalledProcessError(result.returncode, cmd, result.stdout, result.stderr)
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
                
            # Wait between attempts (exponential backoff)
            if attempt < retries - 1:
                wait_time = 2 ** attempt
                self.logger.info(f"Waiting {wait_time} seconds before retry...")
                time.sleep(wait_time)

    def get_channels(self) -> List[str]:
        """Get list of channels to archive - either specified channels or all channels"""
        # If specific channels are specified
        if self.channels_filter:
            self.logger.info(f"Resolving specified channels: {self.channels_filter}")
            return self.channels_filter

        # Otherwise, query Slack for all channels
        # TODO
        # self.logger.info("No specific channels specified, fetching all channels from Slack")
        # try:
        #     result = self._run_slackdump_command(["list", "channels"])
        # except Exception as e:
        #     self.logger.error(f"Failed to get channels: {e}")
        #     return []

    def archive_channels(self, channels: List[str], date: str) -> bool:
        """Archive multiple channels for a given date using slackdump archive"""
        try:
            # Calculate date range 
            target_date = datetime.strptime(date, "%Y-%m-%d")
            start_time = target_date.strftime("%Y-%m-%dT00:00:00")
            end_time = (target_date + timedelta(days=1)).strftime("%Y-%m-%dT00:00:00")
                 
            # Only include channels that haven't been processed yet
            unprocessed_channels = []
            for channel in channels:
                if channel not in self.checkpoint.get("processed_channels", []):
                    unprocessed_channels.append(channel)
            
            if not unprocessed_channels:
                self.logger.info("All channels already processed for this date")
                return True
            
            self.logger.info(f"Archiving {len(unprocessed_channels)} channels for {date}")
            
            # Run slackdump archive with channel IDs directly
            args = [
                "archive",
                "-o", str(self.output_dir / f"{date}.sqlite"),
                "-time-from", start_time,
                "-time-to", end_time
            ] + unprocessed_channels
            
            result = self._run_slackdump_command(args)
            
            if result.returncode == 0:
                # Mark all channels as processed
                for channel in unprocessed_channels:
                    if channel not in self.checkpoint.get("processed_channels", []):
                        self.checkpoint.setdefault("processed_channels", []).append(channel)
                self.logger.info(f"Successfully archived channels: {unprocessed_channels}")
                self._save_checkpoint()
                return True
            else:
                self.logger.error(f"Failed to archive channels: {result.stderr}")
                # Mark all channels as failed for now (could be more granular)
                for channel in unprocessed_channels:
                    if channel not in self.checkpoint.get("failed_channels", []):
                        self.checkpoint.setdefault("failed_channels", []).append(channel)
                self._save_checkpoint()
                return False
                
        except Exception as e:
            self.logger.error(f"Error during archive operation: {e}")
            return False

    def archive_conversations(self, target_date: Optional[str] = None) -> bool:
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
        
        # Get channels
        channels = self.get_channels()
        if not channels:
            self.logger.error("No channels found or failed to retrieve channels")
            return False
        
        self.logger.info(f"Found {len(channels)} channels to process")
        
        # Archive
        success = self.archive_channels(channels, target_date)
        
        if success:
            self.checkpoint["last_successful_date"] = target_date
            self._save_checkpoint()
            self.logger.info(f"Successfully completed archive for {target_date}")
            return True
        else:
            self.logger.warning(f"Archive operation failed for {target_date}")
            return False

    def cleanup_old_archives(self, days_to_keep: int = 30):
        """Remove archive directories older than specified days"""
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        
        # Remove old archive directories
        for dir_path in self.output_dir.glob("archive_*"):
            if dir_path.is_dir() and dir_path.stat().st_mtime < cutoff_date.timestamp():
                try:
                    import shutil
                    shutil.rmtree(dir_path)
                    self.logger.info(f"Removed old archive directory: {dir_path}")
                except Exception as e:
                    self.logger.error(f"Failed to remove {dir_path}: {e}")
        
        # Also remove any legacy zip files
        for file_path in self.output_dir.glob("*.zip"):
            if file_path.stat().st_mtime < cutoff_date.timestamp():
                try:
                    file_path.unlink()
                    self.logger.info(f"Removed old archive file: {file_path}")
                except Exception as e:
                    self.logger.error(f"Failed to remove {file_path}: {e}")


def main():
    # Load .env file if dotenv is available
    if load_dotenv:
        load_dotenv()
    
    parser = argparse.ArgumentParser(description="Archive Slack conversations using slackdump")
    parser.add_argument("workspace", nargs="?", help="Slack workspace name (optional if SLACK_WORKSPACE env var is set)")
    parser.add_argument("-d", "--date", help="Date to archive (YYYY-MM-DD, defaults to today)")
    parser.add_argument("-o", "--output", default="archives", help="Output directory")
    parser.add_argument("--cleanup", type=int, help="Remove archives older than N days")
    parser.add_argument("--auth", choices=["env", "browser"], default="env", 
                       help="Authentication method: env (use SLACK_TOKEN env var) or browser (interactive)")
    parser.add_argument("--channels", nargs="*", help="Specific channels to archive (by ID)")
    parser.add_argument("--list-channels", action="store_true", help="List all channels and exit")
    
    args = parser.parse_args()
    
    # Check if slackdump is installed and find its path
    slackdump_path = None
    possible_paths = [
        "slackdump",  # System PATH
        "/opt/homebrew/bin/slackdump",  # Homebrew on Apple Silicon
        "/usr/local/bin/slackdump",  # Homebrew on Intel
        "/usr/bin/slackdump",  # System install
    ]
    
    for path in possible_paths:
        try:
            result = subprocess.run([path, "version"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                slackdump_path = path
                print(f"Found slackdump at: {path}")
                version_line = result.stdout.split('\n')[0] if result.stdout else "Unknown version"
                print(f"Version: {version_line}")
                break
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            continue
    
    if not slackdump_path:
        print("Error: slackdump not found. Please install it first:")
        print("  macOS: brew install slackdump")
        print("  Other: Download from https://github.com/rusq/slackdump/releases")
        print("\nIf already installed, check your PATH or run:")
        print("  which slackdump")
        sys.exit(1)
    
    # Store slackdump path globally for use in the archiver
    global SLACKDUMP_PATH
    SLACKDUMP_PATH = slackdump_path
    
    # Create archiver with workspace and channel filtering
    try:
        archiver = SlackArchiver(
            workspace=args.workspace,
            output_dir=args.output,
            auth_method=args.auth,
            channels_filter=args.channels
        )
    except ValueError as e:
        print(f"Configuration error: {e}")
        print("\nTo configure via environment variables:")
        print("  export SLACK_WORKSPACE='your-workspace-name'")
        print("  export SLACK_CHANNELS='C03RKP2LW62,C03RKP2LW64'  # optional")
        sys.exit(1)
    
    # Archive
    success = archiver.archive_conversations(args.date)
    
    if success:
        print(f"Archive completed successfully for {args.date or 'today'}")
        sys.exit(0)
    else:
        print(f"Archive completed with errors for {args.date or 'today'}")
        sys.exit(1)

    # [TODO] List channels if requested
    if args.list_channels:
        pass
    
    # [TODO] Cleanup old archives if requested
    if args.cleanup:
        # archiver.cleanup_old_archives(args.cleanup)
        pass

if __name__ == "__main__":
    main()