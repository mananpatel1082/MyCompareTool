#!/bin/bash

# AWS File Comparison Tool Deployment Script
# This script deploys the CloudFormation stack and uploads necessary files

set -e

# Configuration
STACK_NAME="file-comparison-tool"
REGION="us-east-1"
PROJECT_NAME="file-comparison-tool"
NOTIFICATION_EMAIL="manan.patel.1082@gmail.com"
S3_BUCKET_NAME="my-file-comparison-bucket"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if AWS CLI is installed and configured
check_aws_cli() {
    if ! command -v aws &> /dev/null; then
        print_error "AWS CLI is not installed. Please install it first."
        exit 1
    fi
    
    if ! aws sts get-caller-identity &> /dev/null; then
        print_error "AWS CLI is not configured. Please run 'aws configure' first."
        exit 1
    fi
    
    print_status "AWS CLI is installed and configured"
}

# Function to validate parameters
validate_parameters() {
    if [ -z "$NOTIFICATION_EMAIL" ]; then
        print_error "NOTIFICATION_EMAIL is required"
        echo "Usage: $0 <notification-email> <s3-bucket-name>"
        exit 1
    fi
    
    if [ -z "$S3_BUCKET_NAME" ]; then
        print_error "S3_BUCKET_NAME is required"
        echo "Usage: $0 <notification-email> <s3-bucket-name>"
        exit 1
    fi
    
    # Validate email format
    if [[ ! "$NOTIFICATION_EMAIL" =~ ^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$ ]]; then
        print_error "Invalid email format: $NOTIFICATION_EMAIL"
        exit 1
    fi
    
    print_status "Parameters validated successfully"
}

# Function to create S3 bucket if it doesn't exist
create_s3_bucket() {
    print_status "Checking if S3 bucket exists..."
    
    if aws s3 ls "s3://$S3_BUCKET_NAME" 2>&1 | grep -q 'NoSuchBucket'; then
        print_status "Creating S3 bucket: $S3_BUCKET_NAME"
        aws s3 mb "s3://$S3_BUCKET_NAME" --region "$REGION"
        
        # Enable versioning
        aws s3api put-bucket-versioning \
            --bucket "$S3_BUCKET_NAME" \
            --versioning-configuration Status=Enabled
        
        print_status "S3 bucket created successfully"
    else
        print_status "S3 bucket already exists"
    fi
}

# Function to upload files to S3
upload_files_to_s3() {
    print_status "Uploading files to S3..."
    
    # Create directory structure
    print_status "Creating S3 folder structure..."
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "scripts/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "input/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "archive/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "output/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "reports/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "archives/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "logs/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "config/"
    aws s3api put-object --bucket "$S3_BUCKET_NAME" --key "spark-logs/"
    
    print_status "S3 folder structure created successfully"
    
    # Upload Glue job script
    aws s3 cp glue_job.py "s3://$S3_BUCKET_NAME/scripts/"
    
    # Upload Lambda function
    aws s3 cp lambda_function.py "s3://$S3_BUCKET_NAME/scripts/"
    
    # Upload cleanup Lambda function
    aws s3 cp cleanup_lambda.py "s3://$S3_BUCKET_NAME/scripts/"
    
    # Upload monitor Lambda function
    aws s3 cp monitor_lambda.py "s3://$S3_BUCKET_NAME/scripts/"
    
    # Upload configuration file
    aws s3 cp config.json "s3://$S3_BUCKET_NAME/config/"
    
    print_status "Files uploaded successfully"
}

# Function to deploy CloudFormation stack
deploy_cloudformation() {
    print_status "Deploying CloudFormation stack..."
    
    aws cloudformation deploy \
        --template-file cloudformation-simple.yaml \
        --stack-name "$STACK_NAME" \
        --parameter-overrides \
            ProjectName="$PROJECT_NAME" \
            NotificationEmail="$NOTIFICATION_EMAIL" \
            S3BucketName="$S3_BUCKET_NAME" \
        --capabilities CAPABILITY_NAMED_IAM \
        --region "$REGION"
    
    if [ $? -eq 0 ]; then
        print_status "CloudFormation stack deployed successfully"
    else
        print_error "CloudFormation deployment failed"
        exit 1
    fi
}

# Function to update Lambda function code
update_lambda_function() {
    print_status "Updating Lambda function code..."
    
    # Create deployment package
    zip -r lambda-deployment.zip lambda_function.py
    
    # Get Lambda function name from CloudFormation outputs
    LAMBDA_FUNCTION_NAME=$(aws cloudformation describe-stacks \
        --stack-name "$STACK_NAME" \
        --region "$REGION" \
        --query 'Stacks[0].Outputs[?OutputKey==`LambdaFunctionName`].OutputValue' \
        --output text)
    
    if [ -n "$LAMBDA_FUNCTION_NAME" ]; then
        aws lambda update-function-code \
            --function-name "$LAMBDA_FUNCTION_NAME" \
            --zip-file fileb://lambda-deployment.zip \
            --region "$REGION"
        
        # Clean up
        rm lambda-deployment.zip
        
        print_status "Lambda function updated successfully"
    else
        print_warning "Could not find Lambda function name in CloudFormation outputs"
    fi
}

# Function to update Glue job script
update_glue_job() {
    print_status "Updating Glue job script..."
    
    # Get Glue job name from CloudFormation outputs
    GLUE_JOB_NAME=$(aws cloudformation describe-stacks \
        --stack-name "$STACK_NAME" \
        --region "$REGION" \
        --query 'Stacks[0].Outputs[?OutputKey==`GlueJobName`].OutputValue' \
        --output text)
    
    if [ -n "$GLUE_JOB_NAME" ]; then
        # Update the job script location
        aws glue update-job \
            --job-name "$GLUE_JOB_NAME" \
            --job-update "{
                \"Command\": {
                    \"Name\": \"glueetl\",
                    \"ScriptLocation\": \"s3://$S3_BUCKET_NAME/scripts/glue_job.py\",
                    \"PythonVersion\": \"3\"
                }
            }" \
            --region "$REGION"
        
        print_status "Glue job script updated successfully"
    else
        print_warning "Could not find Glue job name in CloudFormation outputs"
    fi
}

# Function to display deployment information
display_deployment_info() {
    print_status "Deployment completed successfully!"
    echo ""
    echo "=== Deployment Information ==="
    echo "Stack Name: $STACK_NAME"
    echo "Region: $REGION"
    echo "S3 Bucket: $S3_BUCKET_NAME"
    echo "Notification Email: $NOTIFICATION_EMAIL"
    echo ""
    echo "=== Next Steps ==="
    echo "1. Upload files to compare to: s3://$S3_BUCKET_NAME/input/"
    echo "2. The system will automatically trigger comparisons when files are uploaded"
    echo "3. Check your email for comparison reports"
    echo "4. View reports in: s3://$S3_BUCKET_NAME/reports/"
    echo ""
    echo "=== Useful Commands ==="
    echo "View stack outputs: aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION"
    echo "View S3 bucket contents: aws s3 ls s3://$S3_BUCKET_NAME --recursive"
    echo "View CloudWatch logs: aws logs describe-log-groups --log-group-name-prefix '/aws' --region $REGION"
}

# Main deployment function
main() {
    echo "=== AWS File Comparison Tool Deployment ==="
    echo ""
    
    # Get parameters from command line
    if [ $# -ne 2 ]; then
        print_error "Usage: $0 <notification-email> <s3-bucket-name>"
        echo "Example: $0 user@example.com my-file-comparison-bucket"
        exit 1
    fi
    
    NOTIFICATION_EMAIL="$1"
    S3_BUCKET_NAME="$2"
    
    # Run deployment steps
    check_aws_cli
    validate_parameters
    create_s3_bucket
    upload_files_to_s3
    deploy_cloudformation
    update_lambda_function
    update_glue_job
    display_deployment_info
}

# Run main function with all arguments
main "$@"
