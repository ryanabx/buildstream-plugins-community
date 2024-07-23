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
#         Seppo Yli-Olli <seppo.yliolli@gmail.com>
"""
meson_wrap_file - plugin for vendoring meson wrap file and patch remotes
==============================================

**Usage:**

.. code:: yaml

   # Specify the meson_wrap_file source kind
   kind: meson_wrap_file

   # Name of the wrap to vendor without .wrap suffix
   wrap: foo

   # A list of aliases to for conversion with tracking.
   aliases:
   - myalias: https://foo/bar/
"""
import configparser
import os
import posixpath
import shutil
import sys

from buildstream import Source, SourceError, utils

from ._utils import HTTPFetcher
import requests


class MesonWrapFile(Source):
    BST_MIN_VERSION = "2.0"

    # We need meson wrap files from original source for tracking and staging
    BST_REQUIRES_PREVIOUS_SOURCES_TRACK = True
    BST_REQUIRES_PREVIOUS_SOURCES_STAGE = True

    def configure(self, node):
        node.validate_keys(
            ["wrap-name", "aliases", "ref", "resolve-url"]
            + Source.COMMON_CONFIG_KEYS
        )

        self.wrap_name = node.get_str("wrap-name")

        self.mirror_directory = os.path.join(
            self.get_mirror_directory(), utils.url_directory_name(self.name)
        )

        self.aliases = node.get_mapping("aliases", {}).strip_node_info()
        self.resolve_url = node.get_bool("resolve-url", True)
        for url in self.aliases.values():
            self.mark_download_url(url, primary=False)

        self.load_ref(node)

    def preflight(self):
        if (sys.version_info[0:2]) < (3, 8):
            raise SourceError("This plugin requires Python 3.8 or newer")

    def get_unique_key(self):
        cache_key = { "version": "1",  "ref": self.ref}
        return cache_key

    def load_ref(self, node):
        ref = node.get_sequence("ref", [])
        self.ref = ref.strip_node_info()
        self.fetchers = []
        self.staged_files = {}
        if not self.ref:
            return
        for item in ref:
            item.validate_keys(["prefix", "suffix", "sha256sum", "filename", "directory"])
            self.staged_files[item.get_str("sha256sum")] = (
                item.get_str("directory"),
                item.get_str("filename"),
            )
            self.fetchers.append(
                HTTPFetcher(
                    self,
                    self.mirror_directory,
                    item.get_str("prefix"),
                    item.get_str("suffix"),
                    item.get_str("sha256sum"),
                )
            )

    def get_ref(self):
        return self.ref

    def set_ref(self, ref, node):
        self.ref = ref
        node["ref"] = ref

    def track(self, *, previous_sources_dir):
        full_path = os.path.join(
            previous_sources_dir,
            "subprojects",
            self.wrap_name + ".wrap",
        )
        if not os.path.exists(full_path):
            raise SourceError("{} does not exist".format(full_path))

        parser = configparser.ConfigParser()
        parser.read(full_path)
        sections = parser.sections()
        if len(sections) != 1:
            raise SourceError("Expected one section, got {}".format(sections))

        section = sections[0]
        if section != "wrap-file":
            raise SourceError("Unhandled wrap {}".format(section))

        wrap_file = parser[section]

        ref = []

        directory = wrap_file.get("directory", fallback=self.wrap_name)

        for key, value in wrap_file.items():
            if key == "source_url":
                prefix, suffix = self._split_url(value)
                sha256sum = wrap_file["source_hash"]
                filename = wrap_file.get(
                    "source_filename",
                    fallback=posixpath.basename(value),
                )
                ref.append({
                    "prefix": prefix,
                    "suffix": suffix,
                    "sha256sum": sha256sum,
                    "filename": filename,
                    "directory": directory,
                })
            elif key == "patch_url":
                prefix, suffix = self._split_url(value)
                sha256sum = wrap_file["patch_hash"]
                filename = wrap_file.get(
                    "source_filename",
                    fallback=posixpath.basename(value),
                )
                ref.append({
                    "prefix": prefix,
                    "suffix": suffix,
                    "sha256sum": sha256sum,
                    "filename": filename,
                    "directory": directory,
                })
        return ref

    def _split_url(self, url):
        for key, value in self.aliases.items():
            if url.startswith(value):
                suffix = url.replace(value, "")
                return key, suffix
        
        prefix, _, suffix = url.rpartition("/")
        return prefix + "/", suffix

    def get_source_fetchers(self):
        return self.fetchers

    def stage(self, directory):
        packagecache = os.path.join(
            directory,
            "subprojects",
            "packagecache",
        )

        for fetcher in self.fetchers:
            dirname, filename = self.staged_files[fetcher.sha256sum]
            packagepath = os.path.join(packagecache, dirname)
            os.makedirs(packagepath)
            shutil.copy2(
                fetcher.mirror_file,
                os.path.join(packagepath, filename),
            )

    def is_cached(self):
        return all(fetcher.is_cached() for fetcher in self.fetchers)


def setup():
    return MesonWrapFile
