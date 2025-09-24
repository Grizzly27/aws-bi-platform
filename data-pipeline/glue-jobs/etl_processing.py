import sys
import boto3
import json
from datetime import datetime
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.dynamicframe import DynamicFrame
from pyspark.context import SparkContext
from pyspark.sql import SparkSession
from pyspark.sql.functions import *
from pyspark.sql.types import *

# Initialize Glue context
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)

# Get job parameters
args = getResolvedOptions(sys.argv, ['JOB_NAME', 'INPUT_BUCKET', 'OUTPUT_BUCKET'])
job.init(args['JOB_NAME'], args)

INPUT_BUCKET = args['INPUT_BUCKET']
OUTPUT_BUCKET = args['OUTPUT_BUCKET']

def process_fred_data():
    """Process FRED data from S3 and prepare for analytics"""
    
    # Read raw FRED data from S3
    input_path = f"s3://{INPUT_BUCKET}/fred-data/"
    
    try:
        # Create dynamic frame from S3
        raw_data_df = glueContext.create_dynamic_frame.from_options(
            connection_type="s3",
            connection_options={"paths": [input_path]},
            format="json"
        )
        
        # Convert to Spark DataFrame
        df = raw_data_df.toDF()
        
        # Flatten the nested JSON structure
        flattened_df = df.select(
            col("series_id"),
            col("ingestion_timestamp"),
            col("source"),
            explode(col("data.observations")).alias("observation")
        ).select(
            col("series_id"),
            col("ingestion_timestamp"),
            col("source"),
            col("observation.date").alias("observation_date"),
            col("observation.value").alias("value"),
            col("observation.realtime_start").alias("realtime_start"),
            col("observation.realtime_end").alias("realtime_end")
        )
        
        # Data cleaning and transformation
        cleaned_df = flattened_df.filter(
            col("value") != "."  # Remove missing values marked as "."
        ).withColumn(
            "value_numeric", 
            when(col("value").rlike("^-?\\d+\\.?\\d*$"), col("value").cast("double"))
            .otherwise(None)
        ).withColumn(
            "observation_date", 
            to_date(col("observation_date"), "yyyy-MM-dd")
        ).withColumn(
            "ingestion_timestamp", 
            to_timestamp(col("ingestion_timestamp"))
        ).withColumn(
            "year", 
            year(col("observation_date"))
        ).withColumn(
            "month", 
            month(col("observation_date"))
        ).withColumn(
            "quarter", 
            quarter(col("observation_date"))
        )
        
        # Add series metadata
        series_metadata = {
            'GDP': {'name': 'Gross Domestic Product', 'unit': 'Billions of Dollars', 'frequency': 'Quarterly'},
            'UNRATE': {'name': 'Unemployment Rate', 'unit': 'Percent', 'frequency': 'Monthly'},
            'CPIAUCSL': {'name': 'Consumer Price Index', 'unit': 'Index 1982-84=100', 'frequency': 'Monthly'},
            'FEDFUNDS': {'name': 'Federal Funds Rate', 'unit': 'Percent', 'frequency': 'Monthly'},
            'DGS10': {'name': '10-Year Treasury Rate', 'unit': 'Percent', 'frequency': 'Daily'},
            'DEXUSEU': {'name': 'US/Euro Exchange Rate', 'unit': 'US Dollars to One Euro', 'frequency': 'Daily'},
            'PAYEMS': {'name': 'Total Nonfarm Payrolls', 'unit': 'Thousands of Persons', 'frequency': 'Monthly'},
            'HOUST': {'name': 'Housing Starts', 'unit': 'Thousands of Units', 'frequency': 'Monthly'},
            'INDPRO': {'name': 'Industrial Production Index', 'unit': 'Index 2017=100', 'frequency': 'Monthly'},
            'RETAILSMNSA': {'name': 'Retail Sales', 'unit': 'Millions of Dollars', 'frequency': 'Monthly'}
        }
        
        # Create metadata DataFrame
        metadata_rows = []
        for series_id, metadata in series_metadata.items():
            metadata_rows.append((series_id, metadata['name'], metadata['unit'], metadata['frequency']))
        
        metadata_schema = StructType([
            StructField("series_id", StringType(), True),
            StructField("series_name", StringType(), True),
            StructField("unit", StringType(), True),
            StructField("frequency", StringType(), True)
        ])
        
        metadata_df = spark.createDataFrame(metadata_rows, metadata_schema)
        
        # Join with metadata
        enriched_df = cleaned_df.join(metadata_df, "series_id", "left")
        
        # Calculate additional metrics
        final_df = enriched_df.withColumn(
            "processing_timestamp", 
            current_timestamp()
        ).withColumn(
            "data_quality_score",
            when(col("value_numeric").isNotNull(), 1.0).otherwise(0.0)
        )
        
        # Write processed data to S3 (partitioned by year and series)
        output_path = f"s3://{OUTPUT_BUCKET}/processed-fred-data/"
        
        final_df.write \
            .mode("overwrite") \
            .partitionBy("year", "series_id") \
            .parquet(output_path)
        
        print(f"Successfully processed and saved data to {output_path}")
        
        # Create summary statistics
        summary_stats = final_df.groupBy("series_id", "series_name") \
            .agg(
                count("*").alias("total_records"),
                countDistinct("observation_date").alias("unique_dates"),
                min("observation_date").alias("min_date"),
                max("observation_date").alias("max_date"),
                avg("value_numeric").alias("avg_value"),
                min("value_numeric").alias("min_value"),
                max("value_numeric").alias("max_value"),
                sum("data_quality_score").alias("valid_records")
            )
        
        # Save summary statistics
        summary_path = f"s3://{OUTPUT_BUCKET}/summary-stats/"
        summary_stats.write \
            .mode("overwrite") \
            .parquet(summary_path)
        
        print(f"Summary statistics saved to {summary_path}")
        
        return final_df.count()
        
    except Exception as e:
        print(f"Error processing FRED data: {e}")
        raise e

def create_dimension_tables():
    """Create dimension tables for analytics"""
    
    # Date dimension
    date_df = spark.sql("""
        SELECT DISTINCT
            observation_date as date_key,
            year(observation_date) as year,
            month(observation_date) as month,
            dayofmonth(observation_date) as day,
            quarter(observation_date) as quarter,
            dayofweek(observation_date) as day_of_week,
            weekofyear(observation_date) as week_of_year
        FROM processed_data
        WHERE observation_date IS NOT NULL
    """)
    
    # Series dimension
    series_df = spark.sql("""
        SELECT DISTINCT
            series_id,
            series_name,
            unit,
            frequency
        FROM processed_data
        WHERE series_id IS NOT NULL
    """)
    
    # Save dimension tables
    date_df.write.mode("overwrite").parquet(f"s3://{OUTPUT_BUCKET}/dimensions/date/")
    series_df.write.mode("overwrite").parquet(f"s3://{OUTPUT_BUCKET}/dimensions/series/")
    
    print("Dimension tables created successfully")

def main():
    """Main ETL execution"""
    try:
        print("Starting ETL processing...")
        
        # Process FRED data
        record_count = process_fred_data()
        
        # Create dimension tables
        create_dimension_tables()
        
        # Log job completion
        job_summary = {
            'job_name': args['JOB_NAME'],
            'execution_timestamp': datetime.now().isoformat(),
            'records_processed': record_count,
            'status': 'SUCCESS',
            'input_bucket': INPUT_BUCKET,
            'output_bucket': OUTPUT_BUCKET
        }
        
        print(f"ETL processing completed successfully. Processed {record_count} records.")
        
    except Exception as e:
        print(f"ETL job failed: {e}")
        raise e

if __name__ == "__main__":
    main()
    job.commit()