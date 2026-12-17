import requests
import apt
import mysql.connector

with open("mirror.toml", "rb") as f:
    config = tomllib.load(f)

db = mysql.connector.connect(
    host=config["DB_HOST"], user=config["DB_USER"], password=config["DB_PASSWORD"]
)
mirror = apt.mirror(config["mirror"], db, config["distributions"])
mirror.syncdb()
mirror.clean_cache()
mirror.sync_cache()