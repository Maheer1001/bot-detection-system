from dotenv import load_dotenv
import os

load_dotenv()


def get_connection_uri():
    dbhost = os.getenv("DBHOST")
    dbname = os.getenv("DBNAME")
    dbuser = os.getenv("DBUSER")
    password = os.getenv("DBPASSWORD")
    sslmode = os.getenv("SSLMODE")
    db_uri = f"host={dbhost} dbname={dbname} user={dbuser} password={password} sslmode={sslmode}"

    return db_uri