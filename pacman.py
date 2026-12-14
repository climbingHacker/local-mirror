import requests
import mysql.connector
import gzip
from pathlib import Path
import os
import gnupg
import datetime
import tarfile
import io
import json

class mirror:
    def __checkdb(self):
        if not self.db:
            raise ValueError("No database")
            return 0
        return 1
    
    def __parseArchDesc(self, desc):
        result = {}
        current_key = None
        for line in desc.readlines():
            line = line.strip()
            if line.startswith("%") and line.endswith("%"):
                current_key = line[1:-1]
                result.setdefault(current_key, "")
            elif(line and current_key):
                if result[current_key] == "":
                    result[current_key] = line
                else:
                    result[current_key] += line
        if not result.get("DEPENDS"):
            result.setdefault("DEPENDS", "")
            result["DEPENDS"] = ""
        return result


    def __init__(self, url, db=None, repos=None,archs=None,  mirrorPath=None, gpg=None):
        """
        Initializes a new instance of the mirror class.
        Args:
            name (str): The name of the mirror
            url (str): The URL of the mirror
            db (mysql.connector.MySQLConnection, optional): The database connection. Defaults to None.
            distros (list, optional): The list of supported distributions. Defaults to None.
        """
        self.url = url
        self.db = db
        self.db_cursor = db.cursor() if db else None
        self.repos = repos
        self.archs = archs
        self.localpath = mirrorPath
        self.gpg = gpg if gpg else gnupg.GPG()
    def syncdb(self):
        if not self._mirror__checkdb:
            return 0
        sql_package_query = """-- sql
                                    INSERT INTO packages (filename, name, repo, base, version, descr, csize, isize, sha256sum, pgpsig, arch, depends) 
                                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                    ON DUPLICATE KEY UPDATE
                                    filename = VALUES(filename),
                                    repo = VALUES(repo),
                                    base = VALUES(base),
                                    version = VALUES(version),
                                    descr = VALUES(descr),
                                    csize = VALUES(csize),
                                    isize = VALUES(isize),
                                    sha256sum = VALUES(sha256sum),
                                    pgpsig = VALUES(pgpsig),
                                    arch = VALUES(arch),
                                    depends = VALUES(depends)
                                    """
        data = []
        for repo in self.repos:
            for arch in self.archs:
                upstreamdb = requests.get(f"{self.url}/{repo}/os/{arch}/{repo}.db.tar.gz")
                if upstreamdb.status_code == 200:
                    with tarfile.open(fileobj=io.BytesIO(upstreamdb.content), mode="r:gz") as tar:
                        tar.extractall(path="./tmp", filter="data")
                    for filename in os.listdir("./tmp"):
                        with open(f"./tmp/{filename}/desc", "r") as f:
                            datafrag = {"DEPENDS": ""}
                            datafrag = self.__parseArchDesc(f)
                            data.append(
                                [
                                    datafrag["FILENAME"],
                                    datafrag["NAME"],
                                    repo,
                                    datafrag["BASE"],
                                    datafrag["VERSION"],
                                    datafrag["DESC"],
                                    datafrag["CSIZE"],
                                    datafrag["ISIZE"],
                                    datafrag["SHA256SUM"],
                                    datafrag["PGPSIG"],
                                    datafrag["ARCH"],
                                    datafrag["DEPENDS"],
                                ]
                            )
        self.db_cursor.executemany(sql_package_query, data)
        self.db.commit()
        return self