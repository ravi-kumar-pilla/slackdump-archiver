# Slack Daily Archiver

A Python-based solution for automatically archiving daily Slack conversations using [slackdump](https://github.com/rusq/slackdump), with built-in checkpoint mechanisms and GitHub Actions automation.

## Features

- Archive all Slack conversations from today (or specified date)
- Checkpoint mechanism to handle API rate limits
- Resume from where it left off if interrupted
- Automated daily archiving via GitHub Actions
- Cloud storage integration (AWS S3, Google Cloud Storage)
- Automatic cleanup of old archives
- Comprehensive logging and error handling

## Setup

### Prerequisites

**Install slackdump**:
   ```bash
   # macOS
   brew install slackdump
   
   # Linux/Windows - Download from releases
   # https://github.com/rusq/slackdump/releases
   ```

### Local Usage

```bash
# Archive today's conversations for all channels
python slack_archiver.py your-workspace-name

# Archive specific date
python slack_archiver.py your-workspace-name -d 2024-01-15

# Archive specific channels only
python slack_archiver.py your-workspace-name --channels C03RKP2LW62 C03RKP2LW64

# Custom output directory
python slack_archiver.py your-workspace-name -o /path/to/archives

# List all channels and exit
python slack_archiver.py your-workspace-name --list-channels

# Using environment variables
export SLACK_WORKSPACE=your-workspace-name
export SLACK_TOKEN=xoxb-
export SLACK_CHANNELS=C03RKP2LW62,C03RKP2LW64 # Optional
python slack_archiver.py

# Cleanup old archives (keep last 30 days)
python slack_archiver.py your-workspace-name --cleanup 30
```

## GitHub Actions Setup

### Required Secrets

Configure these in your repository settings (Settings → Secrets and variables → Actions):

#### Required:
- `SLACK_WORKSPACE`: Your Slack workspace name
- **Authentication (choose ONE option):**
  - `SLACK_TOKEN`: Your Slack Bot User OAuth Token (xoxb-...) **[Recommended]**
  - `SLACK_COOKIE`: Your Slack session cookie (d cookie) **[Alternative]**

#### Optional:
- `SLACK_CHANNELS`: Specific channel ids to archive (comma-separated)
- `AWS_ACCESS_KEY_ID` & `AWS_SECRET_ACCESS_KEY`: For S3 upload
- `AWS_DEFAULT_REGION`: AWS region (default: us-east-1)
- `S3_BUCKET`: AWS S3 bucket name for archive storage

### Getting Slack Credentials

Choose **ONE** of these authentication methods:

#### Option 1: Bot User OAuth Token (Recommended for GitHub Actions)
1. Go to https://api.slack.com/apps
2. Create a new app or select existing app  
3. Go to **OAuth & Permissions**
4. Add required scopes: `channels:read`, `groups:read`, `channels:history`, `im:read`, `mpim:read`, `users:read`
5. Install app to workspace
6. Copy the **Bot User OAuth Token** (starts with `xoxb-`)
7. Set as `SLACK_TOKEN` environment variable

#### Option 2: Session Cookie (Alternative)
1. Open Slack in your browser and login
2. Open Developer Tools (F12) 
3. Go to **Application/Storage → Cookies**
4. Find the `d` cookie value for your workspace
5. Set as `SLACK_COOKIE` environment variable

#### Option 3: Interactive Browser (Local testing only)
- Use `--auth browser` flag
- No environment variables needed

### Workflow Triggers

The GitHub Action runs:
- **Automatically**: Daily at 11:30 PM UTC
- **Manually**: Via workflow_dispatch with optional date/workspace parameters

## Checkpoint Mechanism

The solution includes robust checkpoint handling:

- **Progress Tracking**: Saves which channels have been processed
- **Resume Capability**: Continues from last successful point
- **Rate Limit Handling**: Automatically waits and retries on API limits
- **Partial Success**: Tracks individual channel success/failure

Checkpoint data is stored in `archives/checkpoint.json`:
```json
{
  "last_successful_date": "2024-01-15",
  "processed_channels": ["C1234567890", "C0987654321"]
}
```

## Output Format

Archives are saved as sqlite db:
- **Format**: sqlite
- **Naming**: `YYYY-MM-DD.sqlite`
- **Location**: `archives/` directory
- **Retention**: Configurable cleanup (default: 30 days)

## Rate Limiting

The archiver handles Slack API limits by:
1. **Detecting** rate limit responses
2. **Waiting** 60 seconds before retry
3. **Retrying** up to 3 times per operation
4. **Checkpointing** successful operations
5. **Resuming** from last successful point

## Monitoring

- **Logs**: Detailed logging to `archives/archiver.log`
- **GitHub Actions**: Step summaries and artifact uploads

## Troubleshooting

### Authentication Issues
```bash
# Re-authenticate with slackdump
slackdump workspace new -name your-workspace
```

### Rate Limits
- The script automatically handles rate limits
- Check logs for retry attempts
- Ensure checkpoint.json is preserved between runs

### Missing Channels
- Verify workspace authentication
- Check if you have access to all channels
- Review logs for permission errors

### GitHub Actions Failures
- Check repository secrets are configured correctly
- Verify slackdump installation in the workflow
- Review action logs for specific error messages

## Security Considerations

- **Never commit** Slack tokens or cookies to the repository
- Use GitHub Secrets for sensitive data
- Regularly rotate authentication tokens
- Limit repository access to authorized users
- Consider using separate service accounts for automation
