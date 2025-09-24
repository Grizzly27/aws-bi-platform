import * as cdk from 'aws-cdk-lib';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as glue from 'aws-cdk-lib/aws-glue';
import * as redshift from 'aws-cdk-lib/aws-redshift';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as apigateway from 'aws-cdk-lib/aws-apigateway';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as events from 'aws-cdk-lib/aws-events';
import * as targets from 'aws-cdk-lib/aws-events-targets';
import * as iam from 'aws-cdk-lib/aws-iam';
import { Construct } from 'constructs';

export class BIPlatformStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // S3 Buckets for data storage
    const rawDataBucket = new s3.Bucket(this, 'RawDataBucket', {
      bucketName: 'bi-platform-raw-data',
      versioned: true,
      lifecycleRules: [{
        id: 'DeleteOldVersions',
        expiration: cdk.Duration.days(365),
        noncurrentVersionExpiration: cdk.Duration.days(30),
      }],
    });

    const processedDataBucket = new s3.Bucket(this, 'ProcessedDataBucket', {
      bucketName: 'bi-platform-processed-data',
      versioned: true,
    });

    const userUploadsBucket = new s3.Bucket(this, 'UserUploadsBucket', {
      bucketName: 'bi-platform-user-uploads',
      cors: [{
        allowedMethods: [s3.HttpMethods.GET, s3.HttpMethods.POST, s3.HttpMethods.PUT],
        allowedOrigins: ['*'],
        allowedHeaders: ['*'],
      }],
    });

    // Glue Database and Crawler
    const glueDatabase = new glue.CfnDatabase(this, 'BIDatabase', {
      catalogId: this.account,
      databaseInput: {
        name: 'bi_platform_db',
        description: 'Database for BI Platform data',
      },
    });

    // IAM Role for Glue Jobs
    const glueRole = new iam.Role(this, 'GlueJobRole', {
      assumedBy: new iam.ServicePrincipal('glue.amazonaws.com'),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AWSGlueServiceRole'),
      ],
      inlinePolicies: {
        S3Access: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              effect: iam.Effect.ALLOW,
              actions: ['s3:GetObject', 's3:PutObject', 's3:DeleteObject', 's3:ListBucket'],
              resources: [
                rawDataBucket.bucketArn,
                `${rawDataBucket.bucketArn}/*`,
                processedDataBucket.bucketArn,
                `${processedDataBucket.bucketArn}/*`,
              ],
            }),
          ],
        }),
      },
    });

    // FRED Data Ingestion Glue Job
    const fredIngestionJob = new glue.CfnJob(this, 'FREDIngestionJob', {
      name: 'fred-data-ingestion',
      role: glueRole.roleArn,
      command: {
        name: 'glueetl',
        scriptLocation: `s3://${rawDataBucket.bucketName}/scripts/fred_ingestion.py`,
        pythonVersion: '3',
      },
      defaultArguments: {
        '--job-language': 'python',
        '--job-bookmark-option': 'job-bookmark-enable',
        '--enable-metrics': '',
        '--FRED_API_KEY': process.env.FRED_API_KEY || 'YOUR_FRED_API_KEY_HERE',
        '--OUTPUT_BUCKET': rawDataBucket.bucketName,
      },
      maxRetries: 2,
      timeout: 60,
      glueVersion: '4.0',
    });

    // ETL Processing Glue Job
    const etlJob = new glue.CfnJob(this, 'ETLProcessingJob', {
      name: 'etl-processing',
      role: glueRole.roleArn,
      command: {
        name: 'glueetl',
        scriptLocation: `s3://${rawDataBucket.bucketName}/scripts/etl_processing.py`,
        pythonVersion: '3',
      },
      defaultArguments: {
        '--job-language': 'python',
        '--job-bookmark-option': 'job-bookmark-enable',
        '--enable-metrics': '',
        '--INPUT_BUCKET': rawDataBucket.bucketName,
        '--OUTPUT_BUCKET': processedDataBucket.bucketName,
      },
      maxRetries: 2,
      timeout: 120,
      glueVersion: '4.0',
    });

    // EventBridge rule for daily execution
    const dailyRule = new events.Rule(this, 'DailyDataRefresh', {
      schedule: events.Schedule.cron({ hour: '6', minute: '0' }),
    });

    // Cognito User Pool for authentication
    const userPool = new cognito.UserPool(this, 'BIUserPool', {
      userPoolName: 'bi-platform-users',
      selfSignUpEnabled: true,
      signInAliases: { email: true },
      autoVerify: { email: true },
      passwordPolicy: {
        minLength: 8,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
        requireSymbols: true,
      },
    });

    const userPoolClient = new cognito.UserPoolClient(this, 'BIUserPoolClient', {
      userPool,
      generateSecret: false,
      authFlows: {
        adminUserPassword: true,
        userPassword: true,
        userSrp: true,
      },
    });

    // Lambda function for API backend
    const apiLambda = new lambda.Function(this, 'APILambda', {
      runtime: lambda.Runtime.NODEJS_18_X,
      handler: 'index.handler',
      code: lambda.Code.fromAsset('../backend/dist'),
      environment: {
        USER_POOL_ID: userPool.userPoolId,
        USER_POOL_CLIENT_ID: userPoolClient.userPoolClientId,
        RAW_DATA_BUCKET: rawDataBucket.bucketName,
        PROCESSED_DATA_BUCKET: processedDataBucket.bucketName,
      },
      timeout: cdk.Duration.seconds(30),
    });

    // API Gateway
    const api = new apigateway.RestApi(this, 'BIAPI', {
      restApiName: 'BI Platform API',
      description: 'API for BI Platform',
      defaultCorsPreflightOptions: {
        allowOrigins: apigateway.Cors.ALL_ORIGINS,
        allowMethods: apigateway.Cors.ALL_METHODS,
        allowHeaders: ['Content-Type', 'X-Amz-Date', 'Authorization', 'X-Api-Key'],
      },
    });

    const apiIntegration = new apigateway.LambdaIntegration(apiLambda);
    api.root.addProxy({
      defaultIntegration: apiIntegration,
    });

    // Grant permissions
    rawDataBucket.grantReadWrite(apiLambda);
    processedDataBucket.grantReadWrite(apiLambda);
    userUploadsBucket.grantReadWrite(apiLambda);

    // Outputs
    new cdk.CfnOutput(this, 'APIEndpoint', {
      value: api.url,
      description: 'API Gateway endpoint URL',
    });

    new cdk.CfnOutput(this, 'UserPoolId', {
      value: userPool.userPoolId,
      description: 'Cognito User Pool ID',
    });

    new cdk.CfnOutput(this, 'UserPoolClientId', {
      value: userPoolClient.userPoolClientId,
      description: 'Cognito User Pool Client ID',
    });
  }
}