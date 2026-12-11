
from app.database import Base, engine
from app.models import User, Dataset, AnalysisResult, Report

def initialize_database():
    Base.metadata.create_all(bind=engine)
    print("ANVAYA DATABASE TABLES CREATED SUCCESSFULLY!")

if __name__ == "__main__":
    initialize_database()
