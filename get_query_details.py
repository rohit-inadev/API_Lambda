import json
import os
import boto3
import psycopg2
from psycopg2.extras import RealDictCursor
from botocore.exceptions import ClientError

secrets_client = boto3.client('secretsmanager')


def get_secret(secret_arn):
    """Retrieve secret JSON from AWS Secret Manage"""
    try:
        response = secrets_client.get_secret_value(SecretId=secret_arn)
        return json.loads(response.get("SecretString", "{}"))
    except ClientError as e:
        print(f"Error retrieving secret {secret_arn}: {e}")
        raise


def get_db_connection():
    """Create PostgreSQL database connection using credentials from Secrets Manager."""
    secret_arn = os.environ.get("SECRET_ARN") or os.environ.get("DB_SECRET_ARN")
    if not secret_arn:
        raise ValueError("Environment variable SECRET_ARN or DB_SECRET_ARN must be set")

    secret = get_secret(secret_arn)

    host = secret.get("host") or secret.get("proxy_endpoint")
    port = int(secret.get("port", 5432))
    user = secret.get("username")
    password = secret.get("password")
    dbname = secret.get("dbname") or secret.get("db") or secret.get("database")

    if not all([host, user, password, dbname]):
        raise ValueError("Missing required DB fields in Secrets Manager value")

    return psycopg2.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        dbname=dbname,
        connect_timeout=10
    )


def lambda_handler(event, context):
    conn = None

    try:


        # Parse body from event

        # # 1️⃣ Get Cognito Claims
        # claims = event.get("requestContext", {}).get("authorizer", {}).get("claims", {})
        # if not claims:
        #     return {"statusCode": 401,
        #             "body": json.dumps({"detail": "Unauthenticated User."}),
        #             "headers": {"Content-Type": "application/json"}}
        #
        # username = claims.get("cognito:username")
        # entity_ref = claims.get("custom:entity_ref")
        #
        # if not entity_ref:
        #     return {"statusCode": 401,
        #             "body": json.dumps({"detail": "Missing entity_ref in Cognito claims."}),
        #             "headers": {"Content-Type": "application/json"}}
        #
        # entity_id = int(entity_ref)

        # 2️⃣ Parse Body
        if not event.get("body"):
            return {"statusCode": 400,
                    "body": json.dumps({"detail": "POST body missing."}),
                    "headers": {"Content-Type": "application/json"}}

        body = json.loads(event["body"])
        query_reference = body.get("query_reference")

        if not query_reference:
            return {"statusCode": 400,
                    "body": json.dumps({"detail": "query_reference is required."}),
                    "headers": {"Content-Type": "application/json"}}

        # 3️⃣ Query DB
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT id, query_name, query_as_json, failure, fail_msg, created_at, completed_at
            FROM query_run_recs
            WHERE id = %s AND entity_id = %s
        """, (int(query_reference)))

        record = cur.fetchone()
        cur.close()
        conn.close()

        if not record:
            return {"statusCode": 404,
                    "body": json.dumps({"detail": f"No query found for id {query_reference}"}),
                    "headers": {"Content-Type": "application/json"}}

        # 4️⃣ Success Response
        return {
            "statusCode": 200,
            "body": json.dumps({"data": record}, default=str),
            "headers": {"Content-Type": "application/json"}
        }

    except Exception as e:
        if conn:
            conn.close()
        return {
            "statusCode": 500,
            "body": json.dumps({"detail": f"Error: {str(e)}"}),
            "headers": {"Content-Type": "application/json"}
        }
