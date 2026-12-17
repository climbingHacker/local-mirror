import requests
import mysql.connector
import gzip
from pathlib import Path
import os
import gnupg
import datetime


class mirror:
    def __checkdb(self):
        if not self.db:
            raise ValueError("No database")
            return 0
        return 1

    def __init__(self, url, db=None, distros=None, mirrorPath="./mirror", gpg=None):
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
        self.distros = distros
        self.localpath = mirrorPath
        self.gpg = gpg if gpg else gnupg.GPG()

    def syncdb(self):
        if not self._mirror__checkdb:
            return 0
        sql_package_query = """-- sql
                                    INSERT INTO packages (package, distro, arch, component, version, filename, size, sha256sum) 
                                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                    ON DUPLICATE KEY UPDATE
                                    component = VALUES(component),
                                    version = VALUES(version),
                                    filename = VALUES(filename),
                                    size = VALUES(size),
                                    sha256sum = VALUES(sha256sum)
                                    """
        sql_Release_query = """-- sql
                                    INSERT INTO releases (distro, origin, label, suite, version, codename, date, architecture, components) 
                                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) 
                                    ON DUPLICATE KEY UPDATE
                                    origin = VALUES(origin),
                                    label = VALUES(label),
                                    suite = VALUES(suite),
                                    version = VALUES(version),
                                    codename = VALUES(codename),
                                    date = VALUES(date),
                                    architecture = VALUES(architecture),
                                    components = VALUES(components)
                                    """
        data = []
        for distro in self.distros:
            release_response = requests.get(f"{self.url}/dists/{distro.name}/InRelease")
            release = self.gpg.verify(release_response.text, extra_args=['-o', '-'])
            # TODO: ####################
            # TODO: enforce verification
            # TODO: ####################
            
            for line in release.data.decode("utf-8").splitlines():
                if line.startswith("Origin:"):
                    origin = line.split(":")[1].strip()
                elif line.startswith("Label:"):
                    label = line.split(":")[1].strip()
                elif line.startswith("Suite:"):
                    suite = line.split(":")[1].strip()
                elif line.startswith("Version:"):
                    version = line.split(":")[1].strip()
                elif line.startswith("Codename:"):
                    codename = line.split(":")[1].strip()
                elif line.startswith("Date:"):
                    date = line.replace("Date: ", "")
                    dateobj = datetime.datetime.strptime(date, "%a, %d %b %Y %H:%M:%S %Z")
                    date = dateobj.strftime("%Y-%m-%d")
                elif line.startswith("Architectures:"):
                    architecture = line.split(":")[1].strip()
                elif line.startswith("Components:"):
                    components = line.split(":")[1].strip()
            self.db_cursor.execute(f"""SELECT date FROM releases WHERE distro = "{distro.name}" """)
            tmp = self.db_cursor.fetchone()
            if tmp:
                oldDate = tmp[0].strftime("%Y-%m-%d")
            else:
                oldDate = datetime.date.fromtimestamp(0)
            if oldDate == date:
                print(f"allready Downloaded: {distro.name}")
                continue
            else:
                print(f"{oldDate} != {date}")
            self.db_cursor.execute(sql_Release_query, [distro.name, origin, label, suite, version, codename, date, architecture, components])
            for arch in distro.architectures:
                for component in distro.components:
                    response = requests.get(
                        f"{self.url}/dists/{distro.name}/{component}/binary-{arch}/Packages.gz"
                    )
                    print(f"Downloaded: {distro.name}-{arch}")
                    if response.status_code == 200:
                        response.raw.decode_content = True
                        f = gzip.decompress(
                            response.content
                        )  # Decompress the response content
                        f = f.decode("utf-8")  # Decode the decompressed content
                        folder_path = Path((f"{self.localpath}/{distro.name}/{component}/binary-{arch}"))
                        if not folder_path.exists():
                            print(f"created folder: {folder_path}")
                            folder_path.mkdir(parents=True)
                        with open(f"{self.localpath}/{distro.name}/{component}/binary-{arch}/Packages.gz", "wb+" ) as file:
                            file.write(response.content)

                        for line in f.splitlines():
                            if line.startswith("Package:"):
                                package = line.split(":")[1].strip()
                            elif line.startswith("Version:"):
                                version = line.split(":")[1].strip()
                            elif line.startswith("Filename:"):
                                filename = line.split(":")[1].strip()
                            elif line.startswith("Size:"):
                                size = int(line.split(":")[1].strip())
                            elif line.startswith("SHA256:"):
                                sha256sum = line.split(":")[1].strip()
                                data.append(
                                    [
                                        package,
                                        distro.name,
                                        arch,
                                        component,
                                        version,
                                        filename,
                                        size,
                                        sha256sum,
                                    ]
                                )
                print(f"Parsed {distro.name}")
                self.db_cursor.executemany(sql_package_query, data)
                self.db.commit()
                print(f"Inserrted {distro.name}")
                data = []
        return self
    
    def generateRelease(self, dist):
        self.db_cursor.execute(
            "SELECT * FROM releases WHERE distro = %s", ([dist])
        )
        release = self.db_cursor.fetchone()
        releasestr = f"""
        Origin: {release[1]}\n
        Label: {release[2]}\n
        Suite: {release[3]}\n
        Verion: {release[4]}\n
        Codename: {release[5]}\n
        Date: {release[6].strftime('%Y-%m-%d')}\n
        Architectures: {release[7]}\n
        Components: {release[8]}
        """
        return releasestr

    #def generateInRelease(self, dist):

    def get_pkg_metadata(self, filename):
        self.db_cursor.execute("""SELECT package, distro, arch from packages WHERE filename = %s """, ([filename]))
        data = self.db_cursor.fetchone()
        if data:
            self.db_cursor.fetchall() # TODO: remove sketchy hack
            return {
                'package' : data[0],
                'dist' : data[1],
                'arch' : data[2]
                }

    def package_tracked(self, name, dist=None, arch=None):
        if not self._mirror__checkdb:
            return 0
        self.db_cursor.execute(
            "SELECT * FROM packages_tracked WHERE package = %s AND distro = %s AND arch = %s", ([name, dist, arch])
        )
        if self.db_cursor.fetchone():
            return True
        return False

    def track_package(self, name, dist=None, arch=None):
        if not self._mirror__checkdb:
            return 0
        self.db_cursor.execute(
            "INSERT INTO packages_tracked (package, distro, arch) VALUES (%s, %s, %s)", ([name, dist, arch])
        )
        self.db.commit()
        return True

    def clean_cache(self):
        start_path = f"{self.localpath}/pool"
        for root, dirs, files in os.walk(start_path):
            for file in files:
                path = root.replace(f"{self.localpath}/", "") # form path like in db
                path = os.path.join(path, file)
                self.db_cursor.execute("""SELECT * from packages WHERE filename = %s """, ([path]))
                tmp = self.db_cursor.fetchall()
                if not tmp:
                    os.remove(os.path.join(root, file))
                    print(f"rmed {file}")

    def sync_cache(self):
        self.db_cursor.execute("SELECT * FROM packages_tracked")
        packages = self.db_cursor.fetchall()
        for package in packages:
            self.db_cursor.execute("""SELECT filename from packages WHERE name = %s AND distro = %s AND arch = %s """, ([package[0], ]))
            

class distro:
    components = ["main", "contrib", "non-free", "non-free-firmware"]
    architectures = ["all", "amd64", "i386", "arm64", "armhf"]

    def __init__(self, name, architectures=None, components=None):
        self.name = name
        self.architectures = architectures or self.architectures
        self.components = components or self.components


class component:

    def __init__(self, name):
        self.name = name
        return self


class architecture:
    def __init__(self, arch):
        self.arch = arch
