import mysql.connector
import flask
import tomllib
import apt
import requests
from pathlib import Path
import os
from flask import stream_with_context

CHUNK = 1024 * 1024 # 1Mib

with open("mirror.toml", "rb") as f:
    config = tomllib.load(f)

app = flask.Flask(
    __name__,
    template_folder="./templates",
)
db = mysql.connector.connect(
    host=config["DB_HOST"], user=config["DB_USER"], password=config["DB_PASSWORD"]
)
db_cursor = db.cursor()
db_cursor.execute("USE debian")
mirror = apt.mirror(
    config["mirror"], db, [apt.distro(d) for d in config["distributions"]]
)


@app.route("/")
def index():
    return "test"

@app.route("/debian/dists/<dist>/<component>/binary-<arch>/Packages.gz")
def servePackages(dist, component, arch):
    path = os.path.join(".", "mirror", dist, component, f"binary-{arch}", "Packages.gz")
    return flask.send_file(path, mimetype="application/gzip")

# @app.route("/debian/dists/<dist>/InRelease")
# def serveInRelease(dist):
#     return flask.Response("none")
@app.route("/debian/dists/<dist>/Release")
def serveRelease(dist):
    return flask.Response(mirror.generateRelease(dist))


@app.route("/debian/pool/<component>/<letter>/<package>/<filename>")
def package(component, letter, package, filename):
    metadata = mirror.get_pkg_metadata(f"pool/{component}/{letter}/{package}/{filename}")
    if (mirror.package_tracked(metadata["package"], metadata['dist'], metadata['arch'])
        and Path(f"mirror/pool/{component}/{letter}/{package}/{filename}").exists()
    ):
        path = Path(f"mirror/pool/{component}/{letter}/{package}/{filename}")
        return flask.send_file(path)
    req = requests.get(
        config["mirror"] + f"/pool/{component}/{letter}/{package}/{filename}",
        stream=True,
        timeout=(10, None),
    )
    #req.raw.decode_content = True
    folder_path = Path(
        Path(f"mirror/pool/{component}/{letter}/{package}")
    )  # define folder structure
    if not os.path.exists(folder_path):  # create folders if not exists
        os.makedirs(folder_path)
    file_path = f"mirror/pool/{component}/{letter}/{package}/{filename}.part"
    local = open(
        file_path,
        "wb+",
    )

    @stream_with_context
    def generator():
        try:
            for chunk in req.iter_content(chunk_size=CHUNK):
                if not chunk:  # keep-alive/empty chunks
                    continue
                local.write(chunk)
                yield chunk
        finally:
            local.close()
            req.close()
            os.replace(
                f"mirror/pool/{component}/{letter}/{package}/{filename}.part",
                f"mirror/pool/{component}/{letter}/{package}/{filename}",
            )
            mirror.track_package(metadata["package"], metadata['dist'], metadata['arch'])

    if req.status_code == 200:
        return flask.Response(generator())


if __name__ == "__main__":
    mirror.syncdb()
    mirror.clean_cache()
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
