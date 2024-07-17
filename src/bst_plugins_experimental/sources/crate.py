#
#  Copyright (C) 2024 Seppo Yli-Olli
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
#         Seppo Yli-Olli <seppo.yli-olli@iki.fi>
"""
crate - Automatic updates for single crate
==============================================
This plugin provides ability to fetch a single crate for building from crates.io. It
can be used in conjunction with cargo plugin if desired which in term works for dependencies
but requires a primary source.

**Usage:**

.. code:: yaml

   # Specify the cargo source kind
   kind: crate
   
   # Name of the crate
   crate: my-crate

   # Url of the crates repository to download from (default: https://static.crates.io/crates)
   url: https://static.crates.io/crates/
"""
import os

import requests
from buildstream import Source, SourceError, utils

from ._utils import HTTPFetcher, TarStager, add_alias, translate_url


class CrateSource(Source):
    BST_MIN_VERSION = "2.0"
    BST_EXPORT_MANIFEST = True

    def configure(self, node):
        node.validate_keys(
            ["crate", "url", "ref", "track"] + Source.COMMON_CONFIG_KEYS
        )

        self.crate = node.get_str("crate")
        self.mirror_directory = os.path.join(
            self.get_mirror_directory(), utils.url_directory_name(self.name)
        )

        self.url = node.get_str("url", "https://static.crates.io/crates/")
        self.tracking = node.get_bool("track", False)

        self.load_ref(node)

    def preflight(self):
        pass

    def get_unique_key(self):
        return None

    def load_ref(self, node):
        self.ref = node.get_mapping("ref", None)
        if self.ref is None:
            return
        self.ref.validate_keys({"suffix", "sha256sum"})
        self.ref = self.ref.strip_node_info()
        self.fetcher = HTTPFetcher(
            self,
            self.mirror_directory,
            self.url,
            self.ref["suffix"],
            self.ref["sha256sum"],
        )

    def get_ref(self):
        return self.ref

    def set_ref(self, ref, node):
        node[ref] = ref
        self.ref = ref.strip_node_info()

    def track(self):
        if not self.tracking:
            return None
        url = f"https://crates.io/api/v1/crates/{self.crate}"
        response = requests.get(url, timeout=60)
        if response.status_code != 200:
            raise SourceError(
                f"Got error {response.status_code} querying {self.crate}"
            )
        data = response.json()
        version = data["crate"]["max_version"]
        suffix = f"{self.crate}/{self.crate}-{version}.crate"

        self.fetcher = HTTPFetcher(
            self, self.mirror_directory, self.url, suffix
        )
        return {
            "suffix": suffix,
            "sha256sum": self.fetcher.fetch(),
        }

    def get_source_fetchers(self):
        return [self.fetcher]

    def stage(self, directory):
        stager = TarStager(self.fetcher.mirror_file)
        stager.stage(directory)

    def is_cached(self):
        return self.fetcher.is_cached()

    def export_manifest(self):
        url = translate_url(
            self,
            self.url,
            self.ref["suffix"],
        )
        manifest = {
            "type": "archive",
            "url": url,
            "sha256": self.ref["sha256sum"],
        }
        add_alias(manifest, self.url)
        return manifest


def setup():
    return CrateSource
