from app.database.mongodb import connect_to_mongo

if __name__ == "__main__":
    db = connect_to_mongo()
    print(db.name)