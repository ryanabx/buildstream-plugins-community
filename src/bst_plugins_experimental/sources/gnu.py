#
#  Copyright (C) 2020 Codethink Limited
#  Copyright (C) 2021 Abderrahim Kitouni
#  Copyright (C) 2022 Kyle Rosenberg
#  Copyright (C) 2023 Adrian Vovk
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
#         Kyle Rosenberg <kyle@ekrosenberg.com>
#         Adrian Vovk <adrianvovk@gmail.com>

# History: this source is based on the cpan source, modified to track gnu
# projects by Kyle, and ported to bst2 by Adrian

"""
gnu - automatically track gnu projects
==============================================

**Usage:**

.. code:: yaml

   # Specify the gnu source kind
   kind: gnu

   # name of the project as it appears in the ftp server
   name: autoconf

   # Optionally specify the name of the directory this package is
   # located in on the ftp server (defaults to the project's name)
   dirname: autoconf

   # Optionally specify the mirror you wish to use
   mirror: https://ftpmirror.gnu.org/gnu/

   # Internal source reference: path to the tarball within the mirror,
   # and the sha256sum of the tarball.
   #
   # This will be automatically updated with `bst source track`.
   ref:
     suffix: autoconf/autoconf-2.71.tar.xz
     sha256sum: f14c83cfebcc9427f2c3cea7258bd90df972d92eb26752da4ddad81c87a0faa4
"""

import tarfile
import gzip
import os
import shutil
import re
import urllib.request
from buildstream import Source, SourceError, utils

# Supported compression algorithms, ordered from least-preferred to most-preferred
COMPRESSION = ["gz", "bz2", "xz"]

# Regex that matches files in the GNU ftp index. A match creates a tuple like so:
# (<the path to the tarball>, <the version of the tarball>, <the compression type>)
# https://regex101.com/r/dZ1RQL/11
REGEX = (
    r"\.\/gnu\/({{dirname}}\/.*{{name}}-([0-9][0-9.]*)\.tar\.({exts}))(?!.)"
).format(exts="|".join(COMPRESSION))


def _strip_top_dir_one(member, attr):
    path = getattr(member, attr)
    trail_slash = path.endswith("/")
    path = path.rstrip("/")
    splitted = getattr(member, attr).split("/", 1)
    if len(splitted) == 2:
        new_path = splitted[1]
        if trail_slash:
            new_path += "/"
        setattr(member, attr, new_path)
        return True
    return False


def strip_top_dir(members):
    for member in members:
        if _strip_top_dir_one(member, "path"):
            if member.type == tarfile.LNKTYPE:
                _strip_top_dir_one(member, "linkname")
            yield member


# First we stort by version numbers, then by compression method preference
def _version_sort_key(matched):
    _, version, ext = matched
    version_num = [int(x) for x in version.split(".")]
    ext_pref = COMPRESSION.index(ext)
    return (version_num, ext_pref)


class GnuSource(Source):
    BST_MIN_VERSION = "2.0"

    def configure(self, node):
        node.validate_keys(
            ["suffix", "name", "dirname", "sha256sum", "mirror"]
            + Source.COMMON_CONFIG_KEYS
        )

        self.load_ref(node)

        self.name = node.get_str("name", None)
        if self.name is None:
            raise SourceError(f"{self}: Missing name")
        self.dirname = node.get_str("dirname", self.name)
        self.pattern = REGEX.format(name=self.name, dirname=self.dirname)

        self.orig_mirror = node.get_str(
            "mirror", "https://ftpmirror.gnu.org/gnu/"
        )
        self.mirror = self.translate_url(self.orig_mirror)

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
        old_suffix = self.suffix
        old_hash = self.sha256sum
        self.suffix = self.sha256sum = None

        found = None
        # TODO: is it possible to cache this data somewhere so we only download
        #       this index once per invocation of `bst source track`?
        # TODO: Should we make this URL configurable somehow?
        with urllib.request.urlopen(
            "https://ftp.gnu.org/find.txt.gz"
        ) as response:
            with gzip.open(response, mode="rt") as text:
                versions = re.findall(self.pattern, text.read())
                versions = list(set(versions))  # Remove duplicates
                if len(versions) > 0:
                    versions.sort(reverse=True, key=_version_sort_key)
                    found = versions[0][0]
        if not found:
            raise SourceError(
                f'{self}: "{self.name}" not found in {self.mirror}/{self.dirname}'
            )

        self.suffix = found
        self.sha256sum = self.fetch()

        self.info(f"Found tarball: {found} (hash: {self.sha256sum})")
        if (
            old_hash is not None
            and old_suffix == self.suffix
            and old_hash != self.sha256sum
        ):
            raise SourceError(
                f"{self}: {found} file changed its hash upstream! Potential man-in-the-middle attack!"
            )
        return self.get_ref()

    def _get_mirror_dir(self):
        return os.path.join(
            self.get_mirror_directory(), utils.url_directory_name(self.name)
        )

    def _get_mirror_file(self, sha=None):
        return os.path.join(self._get_mirror_dir(), sha or self.sha256sum)

    def fetch(self):
        url = self.mirror + self.suffix
        self.info(f"Fetching URL: {url}")

        # More or less copied from _downloadablefilesource.py
        try:
            with self.tempdir() as tempdir:
                default_name = os.path.basename(url)
                request = urllib.request.Request(url)
                request.add_header("Accept", "*/*")
                request.add_header("User-Agent", "BuildStream/2")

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
                if self.sha256sum is not None and sha256 != self.sha256sum:
                    raise SourceError(
                        f"{self}: sha256 of {url} has changed! Expected: {self.sha256sum}, got: {sha256}!"
                    )
                os.rename(local_file, self._get_mirror_file(sha256))
                return sha256

        except (
            urllib.error.URLError,
            urllib.error.ContentTooShortError,
            OSError,
        ) as e:
            raise SourceError(
                f"{self}: Error mirroring {url}: {e}", temporary=True
            ) from e

    def stage(self, directory):
        if not os.path.exists(self._get_mirror_file()):
            raise SourceError(
                f"{self}: Cannot find mirror file {self._get_mirror_file()}"
            )
        with tarfile.open(self._get_mirror_file(), "r:*") as tar:
            tar.extractall(
                path=directory, members=strip_top_dir(tar.getmembers())
            )

    def is_cached(self):
        return os.path.isfile(self._get_mirror_file())


def setup():
    return GnuSource
