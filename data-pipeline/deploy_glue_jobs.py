#!/usr/bin/env python3
"""
Deploy Glue jobs to AWS
"""

import boto3
import json
import os
from pathlib import Path

def upload_scripts_to_s3():
    """Upload Glue job scripts to S3"""
    s3_client = boto3.client('s3')
    bucket_name = 'bi-platform-raw-data'
    
    scripts_dir = Path(__file__).parent / 'glue-jobs'
    
    for script_file in scripts_dir.glob('*.py'):
        key = f'scripts/{script_file.name}'
        
        print(f'Uploading {script_file.name} to s3://{bucket_name}/{key}')
        
        s3_client.upload_file(
            str(script_file),
            bucket_name,
            key
        )
        
        print(f'Successfully uploaded {script_file.name}')

def create_glue_jobs():
    """Create or update Glue jobs"""
    glue_client = boto3.client('glue')
    
    jobs = [
        {
            'Name': 'fred-data-ingestion',
            'Role': 'arn:aws:iam::ACCOUNT_ID:role/GlueJobRole',
            'Command': {
                'Name': 'glueetl',
                'ScriptLocation': 's3://bi-platform-raw-data/scripts/fred_ingestion.py',
                'PythonVersion': '3'
            },
            'DefaultArguments': {
                '--job-language': 'python',
                '--job-bookmark-option': 'job-bookmark-enable',
                '--enable-metrics': '',
                '--FRED_API_KEY': os.environ.get('FRED_API_KEY', 'YOUR_FRED_API_KEY_HERE'),
                '--OUTPUT_BUCKET': 'bi-platform-raw-data'
            },
            'MaxRetries': 2,
            'Timeout': 60,
            'GlueVersion': '4.0'
        },
        {
            'Name': 'etl-processing',
            'Role': 'arn:aws:iam::ACCOUNT_ID:role/GlueJobRole',
            'Command': {
                'Name': 'glueetl',
                'ScriptLocation': 's3://bi-platform-raw-data/scripts/etl_processing.py',
                'PythonVersion': '3'
            },
            'DefaultArguments': {
                '--job-language': 'python',
                '--job-bookmark-option': 'job-bookmark-enable',
                '--enable-metrics': '',
                '--INPUT_BUCKET': 'bi-platform-raw-data',
                '--OUTPUT_BUCKET': 'bi-platform-processed-data'
            },
            'MaxRetries': 2,
            'Timeout': 120,
            'GlueVersion': '4.0'
        }
    ]
    
    for job_config in jobs:
        job_name = job_config['Name']
        
        try:
            # Check if job exists
            glue_client.get_job(JobName=job_name)
            
            # Update existing job
            print(f'Updating existing Glue job: {job_name}')
            glue_client.update_job(
                JobName=job_name,
                JobUpdate=job_config
            )
            
        except glue_client.exceptions.EntityNotFoundException:
            # Create new job
            print(f'Creating new Glue job: {job_name}')
            glue_client.create_job(**job_config)
        
        print(f'Successfully configured Glue job: {job_name}')

def main():
    """Main deployment function"""
    print('Starting Glue jobs deployment...')
    
    try:
        # Upload scripts to S3
        upload_scripts_to_s3()
        
        # Create/update Glue jobs
        create_glue_jobs()
        
        print('Glue jobs deployment completed successfully!')
        
    except Exception as e:
        print(f'Deployment failed: {e}')
        raise

if __name__ == '__main__':
    main()