# Slack Daily Archiver

A Python-based solution for automatically archiving daily Slack conversations using [slackdump](https://github.com/rusq/slackdump), with built-in checkpoint mechanisms and GitHub Actions automation.

## Features

- ✅ Archive all Slack conversations from today (or specified date)
- ✅ Checkpoint mechanism to handle API rate limits
- ✅ Resume from where it left off if interrupted
- ✅ Automated daily archiving via GitHub Actions
- ✅ Cloud storage integration (AWS S3, Google Cloud Storage)
- ✅ Automatic cleanup of old archives
- ✅ Comprehensive logging and error handling

## Setup

### Prerequisites

1. **Install slackdump**:
   ```bash
   # macOS
   brew install slackdump
   
   # Linux/Windows - Download from releases
   # https://github.com/rusq/slackdump/releases
   ```

2. **Slack Authentication**:
   - Use slackdump's EZ-Login 3000 for authentication
   - Run: `slackdump workspace new your-workspace`
   - Follow the interactive authentication process
   - Slack token can be generated here - https://api.slack.com/apps and slack cookie is `d` cookie for slack.com

### Local Usage

```bash
# Archive today's conversations
python slack_archiver.py your-workspace-name

# Archive specific date
python slack_archiver.py your-workspace-name -d 2024-01-15

# Custom output directory
python slack_archiver.py your-workspace-name -o /path/to/archives

# Cleanup old archives (keep last 30 days)
python slack_archiver.py your-workspace-name --cleanup 30
```

## GitHub Actions Setup

### Required Secrets

Configure these in your repository settings (Settings → Secrets and variables → Actions):

#### Required:
- `SLACK_TOKEN`: Your Slack xoxc token
- `SLACK_COOKIE`: Your Slack d cookie

#### Optional (for cloud storage):
- `AWS_ACCESS_KEY_ID` & `AWS_SECRET_ACCESS_KEY`: For S3 upload
- `GCP_SA_KEY`: Base64-encoded service account key for GCS
- `SLACK_WEBHOOK_URL`: For failure notifications

### Repository Variables

Configure these in Settings → Secrets and variables → Actions → Variables:

- `SLACK_WORKSPACE`: Your default Slack workspace name
- `S3_BUCKET`: AWS S3 bucket name (if using S3)
- `GCS_BUCKET`: Google Cloud Storage bucket name (if using GCS)
- `AWS_REGION`: AWS region (default: us-east-1)
- `ENABLE_CLOUD_UPLOAD`: Set to 'true' to enable cloud uploads

### Getting Slack Credentials

1. **Browser Method** (Recommended):
   - Open Slack in your browser
   - Open Developer Tools (F12)
   - Go to Application/Storage → Cookies
   - Find `xoxc-*` token and `d` cookie values

2. **slackdump Method**:
   - Run `slackdump workspace new`
   - Follow the interactive authentication
   - Extract tokens from the created configuration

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

Archives are saved as:
- **Format**: ZIP files (slackdump archive format)
- **Naming**: `YYYY-MM-DD_channel-name_channel-id.zip`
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
- **Notifications**: Optional Slack webhook notifications on failure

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

## License

This project is provided as-is for educational and defensive security purposes only.
