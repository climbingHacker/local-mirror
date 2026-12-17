import mysql.connector
import tomllib

with open("mirror.toml", "rb") as f:
    config = tomllib.load(f)

db = mysql.connector.connect(
    host=config["DB_HOST"], user=config["DB_USER"], password=config["DB_PASSWORD"]
)
db_cursor = db.cursor()
db_cursor.execute("CREATE DATABASE IF NOT EXISTS debian")
db_cursor.execute("USE debian")
db_cursor.execute(
    """-- sql
      CREATE TABLE IF NOT EXISTS distros (
        id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        distro VARCHAR(255),
        amd64 BOOLEAN NOT NULL,
        i386 BOOLEAN NOT NULL,
        arm64 BOOLEAN NOT NULL,
        armhf BOOLEAN NOT NULL,
        riscv64 BOOLEAN NOT NULL,
        armel BOOLEAN NOT NULL,
        loong64 BOOLEAN NOT NULL,
        ppc64el BOOLEAN NOT NULL,
        s390x BOOLEAN NOT NULL
      )
      WITH
        SYSTEM VERSIONING
    """
)
db_cursor.execute(
    """-- sql
      CREATE TABLE IF NOT EXISTS releases (
        distro VARCHAR(255) PRIMARY KEY,
        origin VARCHAR(255),
        label VARCHAR(255),
        suite VARCHAR(255),
        version VARCHAR(32),
        codename VARCHAR(32),
        date DATE,
        architecture VARCHAR(255),
        components VARCHAR(255)
      )
      WITH
        SYSTEM VERSIONING
    """
)

db_cursor.execute(
    """-- sql
    CREATE TABLE IF NOT EXISTS packages (
        package VARCHAR(255) NOT NULL,
        distro ENUM({distros}) NOT NULL,
        arch ENUM({architectures}) NOT NULL,
        component VARCHAR(255),
        version VARCHAR(255),
        filename VARCHAR(255),
        size BIGINT,
        sha256sum VARCHAR(64),
        PRIMARY KEY (package, distro, arch)
    ) """.format(
        distros=",".join([f"'{d}'" for d in config["distributions"]]),
        architectures=",".join([f"'{a}'" for a in config["architectures"]]),
    )
)

db_cursor.execute(
    """-- sql
        CREATE TABLE IF NOT EXISTS packages_tracked (
        package VARCHAR(255) NOT NULL PRIMARY KEY,
        distro ENUM({distros}),
        arch ENUM({architectures}))""".format(
        distros=",".join([f"'{d}'" for d in config["distributions"]]),
        architectures=",".join([f"'{a}'" for a in config["architectures"]]),
    )
)
db_cursor.execute(
    """-- sql
    CREATE TABLE IF NOT EXISTS releases (
        origin VARCHAR(128),
        label VARCHAR(128),
        suite VARCHAR(128),
        version VARCHAR(32),
        codename VARCHAR(128),
        date DATE,
        archs VARCHAR(512),
        components VARCHAR(512)
    )
    """
)
db_cursor.execute("CREATE DATABASE IF NOT EXISTS arch")
db_cursor.execute("USE arch")
db_cursor.execute(
    """-- sql
    CREATE TABLE IF NOT EXISTS packages (
        filename VARCHAR(512),
        name VARCHAR(64) PRIMARY KEY,
        repo VARCHAR(64),
        base VARCHAR(64),
        version VARCHAR(64),
        descr VARCHAR(2028),
        csize BIGINT,
        isize BIGINT,
        sha256sum VARCHAR(64),
        arch VARCHAR(32),
        depends VARCHAR(2048)
    ) """.format(
        distros=",".join([f"'{d}'" for d in config["distributions"]]),
        architectures=",".join([f"'{a}'" for a in config["architectures"]]),
    )
)
db_cursor.execute("""-- sql
        CREATE TABLE IF NOT EXISTS packages_tracked (
        package VARCHAR(64) NOT NULL PRIMARY KEY,
        repo VARCHAR(255)
        )"""
)