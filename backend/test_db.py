from app.database import test_database_connection

if __name__ == "__main__":
    version = test_database_connection()
    print("DATABASE CONNECTED SUCCESSFULLY!")
    print(version)