# AWS File Comparison Tool

A comprehensive AWS-based solution for comparing files of any extension using AWS Glue jobs and sending email notifications with detailed comparison reports. Features advanced tabular HTML reports, complete differences analysis, and automatic file management.

## 🚀 Latest Features

- **📊 Tabular HTML Reports** - Professional table format for easy reading
- **🔍 Complete Differences Analysis** - Shows ALL differences (no limits)
- **📧 Enhanced Email Notifications** - HTML reports with detailed differences files
- **🗑️ Automatic File Cleanup** - Input files deleted after successful processing
- **📁 Smart File Archiving** - Organized storage with automatic zipping
- **📄 Detailed Differences Files** - Separate downloadable files with complete analysis
- **🎨 Professional Styling** - Beautiful, responsive HTML reports

## ✨ Key Features

- **Multi-format Support**: Compare text files, CSV files, JSON, XML, and more
- **Flexible Comparison**: Compare 2 or 3 files simultaneously
- **Automated Processing**: Triggered automatically when files are uploaded to S3
- **Comprehensive Reports**: Generate detailed comparison reports with ALL differences
- **Tabular HTML Reports**: Professional table format for easy reading
- **Email Notifications**: Send reports via email using AWS SES with HTML formatting
- **File Archiving**: Automatically archive files after successful comparison
- **Zip Compression**: Create zip files of archived comparisons
- **Automatic Cleanup**: Delete input files after processing and old files after 90 days
- **Complete Differences Analysis**: No limits on the number of differences shown
- **Scalable Architecture**: Built on AWS Glue for handling large files
- **Cost Effective**: Pay only for what you use

## 🏗️ Architecture

```
S3 Upload → Lambda Trigger → Glue Job → Comprehensive Analysis → Tabular HTML Report → File Archiving → Email Notification
```

### Enhanced File Lifecycle

1. **Upload**: Files uploaded to `input/` directory
2. **Automatic Trigger**: Lambda function triggers when files are uploaded
3. **Comprehensive Processing**: Glue job performs detailed file comparison
4. **Report Generation**: Creates text, HTML, and detailed differences files
5. **Smart Archiving**: Files moved to `archive/{timestamp}/` directory
6. **Compression**: Archive folder zipped and stored in `archives/`
7. **Automatic Cleanup**: Input files deleted after successful processing
8. **Enhanced Notification**: Email sent with HTML reports and download links

### Components

1. **S3 Bucket**: Stores input files, reports, archives, and zip files
2. **Lambda Function**: Triggers Glue jobs when files are uploaded
3. **AWS Glue Job**: Performs comprehensive file comparison and archiving
4. **SES**: Sends enhanced email notifications with HTML reports
5. **CloudFormation**: Infrastructure as Code deployment

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd MyCompareTool
```

### 2. Deploy the Infrastructure

```bash
./deploy.sh your-email@example.com your-bucket-name
```

Replace:
- `your-email@example.com` with your email address for notifications
- `your-bucket-name` with a unique S3 bucket name

### 3. Upload Files to Compare

Upload your files to the S3 bucket in the `input/` directory:

```bash
aws s3 cp file1.csv s3://your-bucket-name/input/
aws s3 cp file2.csv s3://your-bucket-name/input/
aws s3 cp file3.csv s3://your-bucket-name/input/  # Optional third file
```

### 4. Check Results

- **Check your email** for the comprehensive comparison report
- **View HTML reports** in S3: `s3://your-bucket-name/reports/`
- **Download detailed differences** files for complete analysis
- **View archived files** in S3: `s3://your-bucket-name/archive/`
- **Download zip files** from: `s3://your-bucket-name/archives/`

## 📊 Enhanced Report Features

### Tabular HTML Reports

The system now generates professional HTML reports with:

- **📋 File Information Table**: Clean tabular display of file details
- **🔍 Differences Table**: All differences shown in organized columns
- **📊 Analysis Tables**: Row and column analysis in table format
- **🎨 Professional Styling**: Beautiful gradients, borders, and responsive design
- **📱 Mobile Friendly**: Responsive design for all devices

### Complete Differences Analysis

- **🔍 All Differences Shown**: No limits on the number of differences displayed
- **📄 Detailed Differences Files**: Separate downloadable files with complete analysis
- **📊 Row-by-Row Analysis**: Every difference identified and documented
- **📈 Column-by-Column Comparison**: Comprehensive column analysis
- **📋 Sample Differences**: Specific examples of changes found

### Email Notifications

Enhanced email notifications include:

- **📧 HTML Report**: Beautiful formatted report embedded in email
- **🔗 Download Links**: Links to detailed differences files
- **📊 Summary Statistics**: Quick overview of comparison results
- **📁 Archive Information**: Details about file archiving and zipping

## 📁 S3 Bucket Structure

```
s3://your-bucket/
├── input/           # Upload files here for comparison
├── archive/         # Archived files by timestamp
│   ├── 20241201_143022/  # Files from Dec 1, 2024 14:30:22
│   └── 20241201_150145/  # Files from Dec 1, 2024 15:01:45
├── reports/         # Comparison reports
│   ├── comparison_report_20241201_143022.txt
│   ├── comparison_report_20241201_143022.html
│   └── detailed_differences_20241201_143022.txt
├── archives/        # Zip files of archives
│   ├── comparison_archive_20241201_143022.zip
│   └── comparison_archive_20241201_150145.zip
└── scripts/         # Lambda and Glue job scripts
```

## 🔧 Configuration

### Environment Variables

The system uses these key environment variables:

- `SES_FROM_EMAIL`: Email address for sending notifications
- `NOTIFICATION_EMAIL`: Email address for receiving notifications
- `S3_BUCKET`: S3 bucket name for file storage
- `AWS_DEFAULT_REGION`: AWS region for services

### Glue Job Parameters

- `S3_BUCKET`: Source S3 bucket
- `FILE1_KEY`: First file to compare
- `FILE2_KEY`: Second file to compare
- `FILE3_KEY`: Third file to compare (optional)
- `OUTPUT_BUCKET`: Bucket for reports
- `RECIPIENT_EMAIL`: Email for notifications

## 📊 File Comparison Features

### Supported File Types

- **Text Files**: `.txt`, `.log`, `.md`
- **CSV Files**: `.csv` with advanced row and column analysis
- **JSON Files**: `.json`
- **XML Files**: `.xml`
- **Any text-based format**

### Advanced Comparison Methods

#### CSV Files (Enhanced)
- **Row-by-row comparison** with detailed analysis
- **Column-by-column analysis** with statistics
- **Complete differences display** (all differences shown)
- **Data type comparison** and validation
- **Statistical analysis** of changes

#### Text Files
- **Line-by-line comparison** with context
- **Hash-based identical file detection**
- **Unique line identification**
- **Common line analysis**

#### Three-File Comparison
- **Common elements** across all files
- **Unique elements** per file
- **Intersection analysis** with detailed statistics

## 📧 Email Setup Guide

### SES Configuration

1. **Verify Email Addresses**:
   ```bash
   aws ses verify-email-identity --email-address your-email@example.com
   ```

2. **Check Verification Status**:
   ```bash
   aws ses list-verified-email-addresses
   ```

3. **Test Email Sending**:
   ```bash
   aws ses send-email --source your-email@example.com --destination ToAddresses=your-email@example.com --message Subject={Data="Test"},Body={Text={Data="Test message"}}
   ```

### Email Features

- **HTML Reports**: Beautiful formatted reports embedded in emails
- **Download Links**: Direct links to detailed differences files
- **Archive Information**: Complete details about file archiving
- **Professional Styling**: Responsive design for all email clients

## 🔍 Monitoring and Logs

### CloudWatch Logs

- **Lambda Logs**: `/aws/lambda/file-comparison-tool-lambda`
- **Glue Job Logs**: `/aws-glue/jobs/file-comparison-tool-glue-job`
- **Output Logs**: `/aws-glue/jobs/output`

### View Logs

```bash
# Lambda logs
aws logs tail /aws/lambda/file-comparison-tool-lambda --follow

# Glue job logs
aws logs tail /aws-glue/jobs/file-comparison-tool-glue-job --follow

# Glue job output logs
aws logs tail /aws-glue/jobs/output --follow
```

### CloudWatch Metrics

Monitor job execution:
- **Job success/failure rates**
- **Execution duration**
- **Error rates**
- **File processing statistics**

## 💰 Cost Optimization

### Tips for Cost Reduction

1. **Use appropriate Glue job capacity** (default: 2 DPUs)
2. **Automatic cleanup** removes old files automatically
3. **Use S3 lifecycle policies** for additional cost savings
4. **Monitor usage** with AWS Cost Explorer

### Estimated Costs (US East)

- **Glue Job**: ~$0.44 per DPU-hour
- **Lambda**: $0.0000002 per request + $0.0000166667 per GB-second
- **S3**: $0.023 per GB-month
- **SES**: $0.10 per 1000 emails

## 🛠️ Troubleshooting

### Common Issues

#### 1. Glue Job Fails
- Check file format compatibility
- Verify S3 permissions
- Check Glue job logs in CloudWatch

#### 2. Email Notifications Not Working
- Verify SES email address is verified
- Check email configuration in config.json
- Review Lambda logs for email errors

#### 3. Files Not Triggering Comparison
- Ensure files are in `input/` directory
- Check file extensions are supported
- Verify Lambda function permissions

#### 4. HTML Reports Not Generated
- Check Glue job logs for HTML generation errors
- Verify S3 permissions for report upload
- Check if files are being processed correctly

### Debug Commands

```bash
# Check stack status
aws cloudformation describe-stacks --stack-name file-comparison-tool

# List S3 objects
aws s3 ls s3://your-bucket-name --recursive

# Check Lambda function
aws lambda get-function --function-name file-comparison-tool-lambda

# Check Glue job
aws glue get-job --job-name file-comparison-tool-glue-job

# Check recent Glue job runs
aws glue get-job-runs --job-name file-comparison-tool-glue-job --max-items 5
```

## 🔒 Security Considerations

### IAM Permissions

The solution creates minimal required permissions:
- **S3 read/write access** to the specified bucket
- **Glue job execution permissions**
- **SES notification permissions**
- **Lambda execution permissions**

### Data Protection

- **Files are processed in memory** (not stored permanently)
- **Reports are stored in S3** with appropriate access controls
- **Email notifications** include only summary information
- **Detailed differences files** are stored securely in S3

## 📈 Scaling

### For Large Files

- **Increase Glue job capacity** (MaxCapacity parameter)
- **Use Glue job bookmarks** for incremental processing
- **Consider using Glue DataBrew** for complex transformations

### For High Volume

- **Implement SQS** for queuing
- **Use Step Functions** for orchestration
- **Consider using Glue workflows**

## 🧹 Cleanup

To remove all resources:

```bash
# Delete CloudFormation stack
aws cloudformation delete-stack --stack-name file-comparison-tool

# Delete S3 bucket (after emptying)
aws s3 rm s3://your-bucket-name --recursive
aws s3 rb s3://your-bucket-name
```

## 📞 Support

For issues and questions:
1. **Check CloudWatch logs** for detailed error information
2. **Review AWS documentation** for service-specific issues
3. **Check IAM permissions** for access issues
4. **Verify email configuration** in SES console
5. **Check file formats** are supported

## 📄 License

This project is licensed under the MIT License.

## 🎉 What's New in This Version

- ✅ **Tabular HTML Reports** - Professional table format for easy reading
- ✅ **Complete Differences Analysis** - All differences shown (no limits)
- ✅ **Enhanced Email Notifications** - HTML reports with download links
- ✅ **Automatic File Cleanup** - Input files deleted after processing
- ✅ **Detailed Differences Files** - Separate downloadable analysis files
- ✅ **Professional Styling** - Beautiful, responsive HTML reports
- ✅ **Comprehensive Documentation** - Updated README with all features