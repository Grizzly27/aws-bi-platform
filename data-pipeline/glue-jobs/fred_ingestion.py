import sys
import boto3
import requests
import json
from datetime import datetime, timedelta
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.context import SparkContext

# Initialize Glue context
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)

# Get job parameters
args = getResolvedOptions(sys.argv, ['JOB_NAME', 'FRED_API_KEY', 'OUTPUT_BUCKET'])
job.init(args['JOB_NAME'], args)

# FRED API configuration
FRED_API_KEY = args['FRED_API_KEY']
OUTPUT_BUCKET = args['OUTPUT_BUCKET']
BASE_URL = 'https://api.stlouisfed.org/fred'

# S3 client
s3_client = boto3.client('s3')

# FRED data series to collect
FRED_SERIES = [
    'GDP',           # Gross Domestic Product
    'UNRATE',        # Unemployment Rate
    'CPIAUCSL',      # Consumer Price Index
    'FEDFUNDS',      # Federal Funds Rate
    'DGS10',         # 10-Year Treasury Rate
    'DEXUSEU',       # US/Euro Exchange Rate
    'PAYEMS',        # Total Nonfarm Payrolls
    'HOUST',         # Housing Starts
    'INDPRO',        # Industrial Production Index
    'RETAILSMNSA'    # Retail Sales
]

def fetch_fred_data(series_id, start_date=None, end_date=None):
    """Fetch data from FRED API for a specific series"""
    url = f"{BASE_URL}/series/observations"
    params = {
        'series_id': series_id,
        'api_key': FRED_API_KEY,
        'file_type': 'json',
        'start_date': start_date or '2020-01-01',
        'end_date': end_date or datetime.now().strftime('%Y-%m-%d')
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data for {series_id}: {e}")
        return None

def upload_to_s3(data, series_id, date_partition):
    """Upload data to S3 with partitioning"""
    key = f"fred-data/year={date_partition[:4]}/month={date_partition[5:7]}/day={date_partition[8:10]}/{series_id}.json"
    
    try:
        s3_client.put_object(
            Bucket=OUTPUT_BUCKET,
            Key=key,
            Body=json.dumps(data),
            ContentType='application/json'
        )
        print(f"Successfully uploaded {series_id} to s3://{OUTPUT_BUCKET}/{key}")
        return True
    except Exception as e:
        print(f"Error uploading {series_id} to S3: {e}")
        return False

def main():
    """Main execution function"""
    current_date = datetime.now().strftime('%Y-%m-%d')
    successful_uploads = 0
    failed_uploads = 0
    
    print(f"Starting FRED data ingestion for {len(FRED_SERIES)} series")
    
    for series_id in FRED_SERIES:
        print(f"Processing series: {series_id}")
        
        # Fetch data from FRED API
        data = fetch_fred_data(series_id)
        
        if data and 'observations' in data:
            # Add metadata
            enriched_data = {
                'series_id': series_id,
                'ingestion_timestamp': datetime.now().isoformat(),
                'source': 'FRED_API',
                'data': data
            }
            
            # Upload to S3
            if upload_to_s3(enriched_data, series_id, current_date):
                successful_uploads += 1
            else:
                failed_uploads += 1
        else:
            print(f"No data received for series {series_id}")
            failed_uploads += 1
    
    # Log summary
    print(f"Ingestion completed: {successful_uploads} successful, {failed_uploads} failed")
    
    # Create job summary
    summary = {
        'job_name': args['JOB_NAME'],
        'execution_date': current_date,
        'successful_uploads': successful_uploads,
        'failed_uploads': failed_uploads,
        'total_series': len(FRED_SERIES),
        'status': 'SUCCESS' if failed_uploads == 0 else 'PARTIAL_SUCCESS'
    }
    
    # Upload job summary
    summary_key = f"job-logs/fred-ingestion/{current_date}/summary.json"
    s3_client.put_object(
        Bucket=OUTPUT_BUCKET,
        Key=summary_key,
        Body=json.dumps(summary),
        ContentType='application/json'
    )

if __name__ == "__main__":
    main()
    job.commit()