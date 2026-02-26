import psycopg2
from psycopg2 import pool
import os
from psycopg2.extras import RealDictCursor
from fastapi import HTTPException
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

SERVER_DATABASE_URL = os.getenv("SERVER_DATABASE_URL")
# print("LOADED DB VALUE:", SERVER_DATABASE_URL)
# Validate that DATABASE_URL is set
if not SERVER_DATABASE_URL:
    raise ValueError(
        "DATABASE_URL environment variable is not set. "
        "Please set it in your .env file or environment variables."
    )

# Global connection pool
pg_pool = None

def init_db_pool():
    """Initialize the database connection pool"""
    global pg_pool
    try:
        if pg_pool is None:
            pg_pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=1,
                maxconn=20,
                dsn=SERVER_DATABASE_URL
            )
            print("Database connection pool created successfully")
    except Exception as e:
        print(f"Error creating database connection pool: {e}")
        raise

def close_db_pool():
    """Close the database connection pool"""
    global pg_pool
    if pg_pool is not None:
        pg_pool.closeall()
        print("Database connection pool closed")

def get_db_connection():
    """Get a connection from the pool"""
    global pg_pool
    if pg_pool is None:
        init_db_pool()
    try:
        connection = pg_pool.getconn()
        connection.autocommit = True
        return connection
    except Exception as e:
        print(f"Error getting connection from pool: {e}")
        raise

def return_db_connection(connection):
    """Return a connection to the pool"""
    global pg_pool
    if pg_pool is not None and connection is not None:
        pg_pool.putconn(connection)

def execute_query(query, values=None):
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute(query, values)
        
        if cursor.description:
            result = cursor.fetchall()
        else:
            result = None
            
    except Exception as e:
        print(str(e), 'db exception')
        raise HTTPException(status_code=500, detail=f"Error executing query: {str(e)}")
    finally:
        if cursor:
            cursor.close()
        return_db_connection(connection)
    return result

def execute_query_many(query, values):
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        
        # execute_many is more efficient but standard cursor.executemany might not support formatted values in the same way depending on usage
        for record in values:
            cursor.execute(query, record)
        
        result = None
    except Exception as e:
        print(str(e), 'db exception')
        raise HTTPException(status_code=500, detail=f"Error executing query: {str(e)}")
    finally:
        if cursor:
            cursor.close()
        return_db_connection(connection)
    return result
