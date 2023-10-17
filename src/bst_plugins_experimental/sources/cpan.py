#
#  Copyright (C) 2020 Codethink Limited
#  Copyright (C) 2021 Abderrahim Kitouni
#
#  This program is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation; either
#  version 2 of the License, or (at your option) any later version.
#
#  This library is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.	 See the GNU
#  Lesser General Public License for more details.
#
#  You should have received a copy of the GNU Lesser General Public
#  License along with this library. If not, see <http://www.gnu.org/licenses/>.
#
#  Authors:
#         Valentin David <valentin.david@codethink.co.uk>
#         Abderrahim Kitouni <akitouni@gnome.org>

import stat
import zipfile
import codecs
import tarfile
import gzip
import os
import shutil
import urllib.request
from buildstream import Source, SourceError, utils


PKG_INDEX = "modules/02packages.details.txt.gz"
BY_AUTHOR = "authors/id/"
UTF_CODEC = codecs.lookup("utf-8")


def strip_top_dir(members, attr):
    for member in members:
        path = getattr(member, attr)
        trail_slash = path.endswith("/")
        path = path.rstrip("/")
        splitted = getattr(member, attr).split("/", 1)
        if len(splitted) == 2:
            new_path = splitted[1]
            if trail_slash:
                new_path += "/"
            setattr(member, attr, new_path)
            yield member


class CpanSource(Source):
    BST_MIN_VERSION = "2.0"

    def configure(self, node):
        node.validate_keys(
            ["name", "suffix", "sha256sum", "index"]
            + Source.COMMON_CONFIG_KEYS
        )

        self.load_ref(node)
        self.name = node.get_str("name", None)
        if self.name is None:
            raise SourceError(f"{self}: Missing name")
        self.orig_index = node.get_str("index", "https://cpan.metacpan.org/")
        self.index = self.translate_url(self.orig_index)

    def preflight(self):
        pass

    def get_unique_key(self):
        return [self.suffix, self.sha256sum]

    def load_ref(self, node):
        self.sha256sum = node.get_str("sha256sum", None)
        self.suffix = node.get_str("suffix", None)

    def get_ref(self):
        if self.suffix is None or self.sha256sum is None:
            return None
        return {"suffix": self.suffix, "sha256sum": self.sha256sum}

    def set_ref(self, ref, node):
        node["suffix"] = self.suffix = ref["suffix"]
        node["sha256sum"] = self.sha256sum = ref["sha256sum"]

    def track(self):
        found = None
        with urllib.request.urlopen(f"{self.index}{PKG_INDEX}") as response:
            with gzip.GzipFile(fileobj=response) as data:
                listing = UTF_CODEC.streamreader(data)
                while True:
                    line = listing.readline()
                    if not line:
                        break
                    line = line.rstrip("\r\n")
                    if len(line) == 0:
                        break
                while True:
                    line = listing.readline()
                    if not line:
                        break
                    line = line.rstrip("\r\n")
                    package, _, url = line.split()
                    if package == self.name:
                        found = url
                        break
        if not found:
            raise SourceError(
                f'{self}: "{self.name}" not found in {self.index}'
            )

        self.suffix = BY_AUTHOR + found
        self.sha256sum = self.fetch()
        return self.get_ref()

    def _get_mirror_dir(self):
        return os.path.join(
            self.get_mirror_directory(), utils.url_directory_name(self.name)
        )

    def _get_mirror_file(self, sha=None):
        return os.path.join(self._get_mirror_dir(), sha or self.sha256sum)

    def fetch(self):
        url = self.index + self.suffix

        # More or less copied from _downloadablefilesource.py
        try:
            with self.tempdir() as tempdir:
                default_name = os.path.basename(url)
                request = urllib.request.Request(url)
                request.add_header("Accept", "*/*")
                request.add_header("User-Agent", "BuildStream/1")

                with urllib.request.urlopen(request) as response:
                    info = response.info()
                    filename = info.get_filename(default_name)
                    filename = os.path.basename(filename)
                    local_file = os.path.join(tempdir, filename)
                    with open(local_file, "wb") as dest:
                        shutil.copyfileobj(response, dest)

                if not os.path.isdir(self._get_mirror_dir()):
                    os.makedirs(self._get_mirror_dir())

                sha256 = utils.sha256sum(local_file)
                os.rename(local_file, self._get_mirror_file(sha256))
                return sha256

        except (
            urllib.error.URLError,
            urllib.error.ContentTooShortError,
            OSError,
        ) as e:
            raise SourceError(
                f"{self}: Error mirroring {url}: {e}",
                temporary=True,
            ) from e

    def stage(self, directory):
        if not os.path.exists(self._get_mirror_file()):
            raise SourceError(
                f"{self}: Cannot find mirror file {self._get_mirror_file()}"
            )
        if self.suffix.endswith(".zip"):
            with zipfile.ZipFile(self._get_mirror_file(), mode="r") as zipf:
                exec_rights = (stat.S_IRWXU | stat.S_IRWXG | stat.S_IRWXO) & ~(
                    stat.S_IWGRP | stat.S_IWOTH
                )
                noexec_rights = exec_rights & ~(
                    stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
                )
                # Taken from zip plugin. It is needed to ensure reproducibility of permissions
                for member in strip_top_dir(zipf.infolist(), "filename"):
                    written = zipf.extract(member, path=directory)
                    rel = os.path.relpath(written, start=directory)
                    assert not os.path.isabs(rel)
                    rel = os.path.dirname(rel)
                    while rel:
                        os.chmod(os.path.join(directory, rel), exec_rights)
                        rel = os.path.dirname(rel)

                    if os.path.islink(written):
                        pass
                    elif os.path.isdir(written):
                        os.chmod(written, exec_rights)
                    else:
                        os.chmod(written, noexec_rights)
        else:
            with tarfile.open(self._get_mirror_file(), "r:gz") as tar:
                tar.extractall(
                    path=directory,
                    members=strip_top_dir(tar.getmembers(), "path"),
                )

    def is_cached(self):
        return os.path.isfile(self._get_mirror_file())


def setup():
    return CpanSource
