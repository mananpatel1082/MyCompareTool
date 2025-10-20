# Email Notification Setup Guide

## Issue: No Email Notifications Received

You're not receiving email notifications because of the following common issues:

### 1. **Hardcoded Placeholder Email Address** ✅ FIXED
- **Problem**: The code was using `'noreply@yourdomain.com'` (placeholder)
- **Solution**: Now uses `SES_FROM_EMAIL` environment variable

### 2. **AWS SES Email Verification Required**
- **Problem**: AWS SES requires email addresses to be verified before sending
- **Solution**: Verify both FROM and TO email addresses in AWS SES Console

### 3. **Missing Environment Variables**
- **Problem**: Email configuration not properly set
- **Solution**: Set proper environment variables

## Quick Fix Steps

### Step 1: Run Email Verification Script
```bash
python3 verify_email_setup.py
```

This script will:
- Check your AWS credentials
- Verify SES availability in your region
- Check if email addresses are verified
- Send a test email if possible
- Provide specific troubleshooting steps

### Step 2: Verify Email Addresses in AWS SES Console

1. **Go to AWS SES Console**: https://console.aws.amazon.com/ses/
2. **Navigate to "Verified identities"**
3. **Verify your FROM email address**:
   - Click "Create identity"
   - Select "Email address"
   - Enter your FROM email (e.g., `noreply@yourdomain.com`)
   - Click "Create identity"
   - Check your email and click the verification link

4. **Verify your TO email address**:
   - Repeat the same process for your notification email
   - This is the email where you want to receive reports

### Step 3: Set Environment Variables

```bash
# Set your verified email addresses
export SES_FROM_EMAIL="noreply@yourdomain.com"  # Replace with your verified FROM email
export NOTIFICATION_EMAIL="your-email@example.com"  # Replace with your email

# Optional: Set SNS topic for fallback notifications
export SNS_TOPIC_ARN="arn:aws:sns:us-east-1:123456789012:file-comparison-notifications"
```

### Step 4: Update Deploy Script (if needed)

Your `deploy.sh` already has:
```bash
NOTIFICATION_EMAIL="manan.patel.1082@gmail.com"
```

But you may need to update the FROM email address in the CloudFormation template.

### Step 5: Redeploy

```bash
./deploy.sh
```

## Common SES Issues

### "MessageRejected" Error
- **Cause**: Email address not verified in SES
- **Fix**: Verify the email address in AWS SES Console

### "MailFromDomainNotVerifiedException" Error
- **Cause**: Domain not verified
- **Fix**: Either verify the domain or use a verified email address

### "SES not available in this region"
- **Cause**: SES not available in your AWS region
- **Fix**: Use us-east-1, us-west-2, or eu-west-1

## Testing

After setup, test your email notifications:

1. **Run the verification script**:
   ```bash
   python3 verify_email_setup.py
   ```

2. **Trigger a file comparison**:
   - Upload files to your S3 bucket's input folder
   - Check CloudWatch logs for email sending status
   - Check your email inbox

## Troubleshooting

### Check CloudWatch Logs
```bash
# Check Glue job logs
aws logs tail /aws-glue/jobs/file-comparison-tool-glue-job --follow

# Check Lambda logs
aws logs tail /aws/lambda/file-comparison-tool-lambda --follow
```

### Check SES Sending Statistics
- Go to AWS SES Console
- Navigate to "Sending statistics"
- Check for bounce/complaint rates

## Fallback Notifications

If SES fails, the system will try to use SNS as a fallback. Make sure your SNS topic is configured and you've subscribed to it.

## Cost Considerations

- **SES**: $0.10 per 1000 emails
- **SNS**: $0.50 per million notifications
- **Free tier**: 62,000 emails per month (if you're in SES sandbox mode)
