import json
import boto3
import os
from datetime import datetime
from typing import Dict, Any

class FileComparisonLambda:
    """
    Lambda function to handle S3 events and trigger Glue jobs for file comparison
    """
    
    def __init__(self):
        self.glue_client = boto3.client('glue')
        self.s3_client = boto3.client('s3')
        self.ses_client = boto3.client('ses')
        self.sns_client = boto3.client('sns')
        
    def lambda_handler(self, event: Dict[str, Any], context: Any) -> Dict[str, Any]:
        """
        Main Lambda handler function
        """
        print(f"Received event: {json.dumps(event)}")
        
        try:
            # Get bucket name from environment or event
            bucket = os.environ.get('S3_BUCKET')
            if not bucket:
                # Try to get from S3 event
                for record in event.get('Records', []):
                    if record.get('eventName', '').startswith('ObjectCreated'):
                        bucket = record['s3']['bucket']['name']
                        break
            
            if not bucket:
                raise ValueError("S3_BUCKET environment variable not set and no bucket found in event")
            
            # Check for files ready for comparison
            files_to_compare = self.check_for_comparison_files(bucket)
            
            if len(files_to_compare) >= 2:
                print(f"Found {len(files_to_compare)} files ready for comparison")
                
                # Trigger comparison with the 2 most recent files (or 3 if available)
                comparison_files = files_to_compare[:3] if len(files_to_compare) >= 3 else files_to_compare[:2]
                
                success = self.trigger_file_comparison(bucket, comparison_files)
                
                if success:
                    return {
                        'statusCode': 200,
                        'body': json.dumps({
                            'message': f'File comparison initiated with {len(comparison_files)} files',
                            'files': [f['key'] for f in comparison_files],
                            'timestamp': datetime.now().isoformat()
                        })
                    }
                else:
                    return {
                        'statusCode': 400,
                        'body': json.dumps({
                            'message': 'Failed to trigger file comparison',
                            'timestamp': datetime.now().isoformat()
                        })
                    }
            else:
                print(f"Not enough files for comparison. Found: {len(files_to_compare)}")
                return {
                    'statusCode': 200,
                    'body': json.dumps({
                        'message': f'Waiting for more files. Found {len(files_to_compare)} files',
                        'timestamp': datetime.now().isoformat()
                    })
                }
            
        except Exception as e:
            print(f"Error processing event: {str(e)}")
            return {
                'statusCode': 500,
                'body': json.dumps({
                    'error': str(e),
                    'timestamp': datetime.now().isoformat()
                })
            }
    
    def should_compare_file(self, key: str) -> bool:
        """
        Determine if a file should trigger a comparison
        """
        # Only process files in the input directory
        if not key.startswith('input/'):
            return False
        
        # Check file extension
        supported_extensions = ['.txt', '.csv', '.json', '.xml', '.log']
        file_ext = os.path.splitext(key)[1].lower()
        
        return file_ext in supported_extensions
    
    def check_for_comparison_files(self, bucket: str) -> list:
        """
        Check if there are at least 2 files in the input directory ready for comparison
        """
        try:
            # List all files in input directory
            response = self.s3_client.list_objects_v2(
                Bucket=bucket,
                Prefix='input/',
                Delimiter='/'
            )
            
            files = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    key = obj['Key']
                    if not key.endswith('/') and self.should_compare_file(key):
                        files.append({
                            'key': key,
                            'last_modified': obj['LastModified'],
                            'size': obj['Size']
                        })
            
            # Sort by last modified time (newest first)
            files.sort(key=lambda x: x['last_modified'], reverse=True)
            
            print(f"Found {len(files)} files in input directory")
            return files
            
        except Exception as e:
            print(f"Error checking for comparison files: {str(e)}")
            return []
    
    def trigger_file_comparison(self, bucket: str, files_to_compare: list):
        """
        Trigger Glue job for file comparison
        """
        try:
            # Get job parameters from environment
            glue_job_name = os.environ.get('GLUE_JOB_NAME')
            s3_bucket = os.environ.get('S3_BUCKET', bucket)
            
            if not glue_job_name:
                raise ValueError("GLUE_JOB_NAME environment variable not set")
            
            if len(files_to_compare) < 2:
                print(f"Not enough files to compare. Found: {len(files_to_compare)}")
                return False
            
            # Prepare job arguments
            job_arguments = {
                '--S3_BUCKET': s3_bucket,
                '--FILE1_KEY': files_to_compare[0]['key'],
                '--FILE2_KEY': files_to_compare[1]['key'],
                '--OUTPUT_BUCKET': s3_bucket,
                '--RECIPIENT_EMAIL': os.environ.get('RECIPIENT_EMAIL', ''),
                '--JOB_NAME': f"file-comparison-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            }
            
            # Add third file if available
            if len(files_to_compare) >= 3:
                job_arguments['--FILE3_KEY'] = files_to_compare[2]['key']
            
            print(f"Starting Glue job: {glue_job_name}")
            print(f"Job arguments: {job_arguments}")
            
            # Start the Glue job
            response = self.glue_client.start_job_run(
                JobName=glue_job_name,
                Arguments=job_arguments
            )
            
            job_run_id = response['JobRunId']
            print(f"Glue job started with ID: {job_run_id}")
            
            # Send notification about job start
            file_keys = [f['key'] for f in files_to_compare]
            self.send_job_start_notification(job_run_id, file_keys)
            
            return True
            
        except Exception as e:
            print(f"Error triggering Glue job: {str(e)}")
            self.send_error_notification(str(e))
            raise
    
    def find_files_to_compare(self, bucket: str, trigger_key: str) -> list:
        """
        Find files to compare based on the trigger file
        """
        try:
            # List objects in the input directory
            response = self.s3_client.list_objects_v2(
                Bucket=bucket,
                Prefix='input/',
                Delimiter='/'
            )
            
            files = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    key = obj['Key']
                    if key != trigger_key and not key.endswith('/'):
                        files.append(key)
            
            # Add the trigger file
            files.insert(0, trigger_key)
            
            # Sort files by modification time (newest first)
            files_with_time = []
            for file_key in files:
                try:
                    obj_response = self.s3_client.head_object(Bucket=bucket, Key=file_key)
                    files_with_time.append({
                        'key': file_key,
                        'last_modified': obj_response['LastModified']
                    })
                except:
                    # If we can't get metadata, use current time
                    files_with_time.append({
                        'key': file_key,
                        'last_modified': datetime.now()
                    })
            
            # Sort by last modified time and return keys
            files_with_time.sort(key=lambda x: x['last_modified'], reverse=True)
            return [f['key'] for f in files_with_time[:3]]  # Limit to 3 files
            
        except Exception as e:
            print(f"Error finding files to compare: {str(e)}")
            return [trigger_key]  # Fallback to just the trigger file
    
    def send_job_start_notification(self, job_run_id: str, files: list):
        """
        Send notification when job starts
        """
        try:
            topic_arn = os.environ.get('SNS_TOPIC_ARN')
            if not topic_arn:
                print("SNS_TOPIC_ARN not set, skipping notification")
                return
            
            subject = "File Comparison Job Started"
            message = f"""
File comparison job has been started.

Job Run ID: {job_run_id}
Files to compare: {', '.join(files)}
Timestamp: {datetime.now().isoformat()}

The job is now processing the files. You will receive another notification when the comparison is complete.
"""
            
            self.sns_client.publish(
                TopicArn=topic_arn,
                Subject=subject,
                Message=message
            )
            
            print("Job start notification sent")
            
        except Exception as e:
            print(f"Error sending job start notification: {str(e)}")
    
    def send_error_notification(self, error_message: str):
        """
        Send error notification
        """
        try:
            topic_arn = os.environ.get('SNS_TOPIC_ARN')
            if not topic_arn:
                print("SNS_TOPIC_ARN not set, skipping error notification")
                return
            
            subject = "File Comparison Job Error"
            message = f"""
An error occurred while processing file comparison:

Error: {error_message}
Timestamp: {datetime.now().isoformat()}

Please check the CloudWatch logs for more details.
"""
            
            self.sns_client.publish(
                TopicArn=topic_arn,
                Subject=subject,
                Message=message
            )
            
            print("Error notification sent")
            
        except Exception as e:
            print(f"Error sending error notification: {str(e)}")

# Initialize the handler
file_comparison_lambda = FileComparisonLambda()

def lambda_handler(event, context):
    """
    AWS Lambda entry point
    """
    return file_comparison_lambda.lambda_handler(event, context)
