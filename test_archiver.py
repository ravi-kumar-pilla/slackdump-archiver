#!/usr/bin/env python3
"""
Test script for Slack Archiver

This script performs basic validation of the slack_archiver.py functionality.
"""

import os
import sys
import tempfile
import shutil
from pathlib import Path
import subprocess

def test_script_syntax():
    """Test that the Python script has valid syntax"""
    print("🧪 Testing script syntax...")
    try:
        result = subprocess.run([sys.executable, "-m", "py_compile", "slack_archiver.py"], 
                               capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Script syntax is valid")
            return True
        else:
            print(f"❌ Syntax error: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Failed to test syntax: {e}")
        return False

def test_help_output():
    """Test that the script shows help output"""
    print("🧪 Testing help output...")
    try:
        result = subprocess.run([sys.executable, "slack_archiver.py", "--help"], 
                               capture_output=True, text=True, timeout=10)
        if "Archive Slack conversations" in result.stdout:
            print("✅ Help output looks correct")
            return True
        else:
            print(f"❌ Unexpected help output: {result.stdout}")
            return False
    except Exception as e:
        print(f"❌ Failed to test help: {e}")
        return False

def test_checkpoint_functionality():
    """Test checkpoint file creation and loading"""
    print("🧪 Testing checkpoint functionality...")
    try:
        # Import the SlackArchiver class
        sys.path.insert(0, '.')
        from slack_archiver import SlackArchiver
        
        # Create a temporary directory for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            archiver = SlackArchiver("test-workspace", temp_dir)
            
            # Test checkpoint saving
            archiver.checkpoint["test_key"] = "test_value"
            archiver._save_checkpoint()
            
            checkpoint_file = Path(temp_dir) / "checkpoint.json"
            if checkpoint_file.exists():
                print("✅ Checkpoint file creation works")
                
                # Test checkpoint loading
                new_archiver = SlackArchiver("test-workspace", temp_dir)
                if new_archiver.checkpoint.get("test_key") == "test_value":
                    print("✅ Checkpoint loading works")
                    return True
                else:
                    print("❌ Checkpoint loading failed")
                    return False
            else:
                print("❌ Checkpoint file not created")
                return False
                
    except Exception as e:
        print(f"❌ Checkpoint test failed: {e}")
        return False

def test_github_action_syntax():
    """Test that the GitHub Action YAML is valid"""
    print("🧪 Testing GitHub Action syntax...")
    try:
        import yaml
        
        workflow_file = Path(".github/workflows/daily-slack-archive.yml")
        if not workflow_file.exists():
            print("❌ GitHub Action workflow file not found")
            return False
            
        with open(workflow_file, 'r') as f:
            yaml.safe_load(f)
        
        print("✅ GitHub Action YAML syntax is valid")
        return True
        
    except ImportError:
        print("⚠️  PyYAML not installed, skipping YAML validation")
        return True
    except Exception as e:
        print(f"❌ GitHub Action syntax error: {e}")
        return False

def test_slackdump_availability():
    """Test if slackdump is available (optional)"""
    print("🧪 Testing slackdump availability...")
    try:
        result = subprocess.run(["slackdump", "--help"], 
                               capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print("✅ slackdump is available")
            return True
        else:
            print("⚠️  slackdump not found (install with: brew install slackdump)")
            return True  # This is optional for testing
    except FileNotFoundError:
        print("⚠️  slackdump not found (install with: brew install slackdump)")
        return True  # This is optional for testing
    except Exception as e:
        print(f"⚠️  Could not test slackdump: {e}")
        return True

def main():
    """Run all tests"""
    print("🚀 Running Slack Archiver validation tests...\n")
    
    tests = [
        test_script_syntax,
        test_help_output,
        test_checkpoint_functionality,
        test_github_action_syntax,
        test_slackdump_availability,
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        print()  # Empty line between tests
    
    print(f"📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! The solution is ready to use.")
        return 0
    else:
        print("⚠️  Some tests failed. Please review the output above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())