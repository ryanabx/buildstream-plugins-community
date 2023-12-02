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
#         Seppo Yli-Olli <seppo.yliolli@gmail.com>

import os

from buildstream import Source, SourceError, utils


class MesonWrapFile(Source):
    BST_MIN_VERSION = "2.0"

    # We need the actual repo present to handle wraps
    BST_REQUIRES_PREVIOUS_SOURCES_FETCH = True
    BST_REQUIRES_PREVIOUS_SOURCES_TRACK = True
    BST_REQUIRES_PREVIOUS_SOURCES_STAGE  = True

    def configure(self, node):
        node.validate_keys(
            ["wrap-file"]
            + Source.COMMON_CONFIG_KEYS
        )
        
        self.wrap_name = node.get_str("wrap-name")

        self.load_ref(node)

    def preflight(self):
        self.meson = utils.get_host_tool("meson")

    def get_unique_key(self):
        return self.get_ref

    def load_ref(self, node):
        self.ref = node.get_mapping("ref", None)
        if ref is not None:
            self.wrap_hash = ref.get_str("wrap-hash")
            self.directory = ref.get_str("directory")

    def get_ref(self):
        return self.ref

    def set_ref(self, ref, node):
        self.ref = ref
        node["ref"] = ref

    def track(self, *, previous_sources_dir):
        full_path = os.path.join(
            previous_sources_dir,
            "subprojects",
            self.wrap_name + ".wrap"
        )
        if not os.path.exists(full_path):
            raise SourceError("{} does not exist".format(full_path)

        parser = configparser.ConfigParser()
        parser.read(full_path)

        if len(sections) != 1:
            raise SourceError("Expected one section, got {}".format(sections))

        section = sections[0]
        if section != "wrap-file":
            raise SourceError("Unhandled wrap {}".format(section))


        wrap_file = read_wrap(previous_sources_dir, self.wrap_name)
        if "source_url" in wrap_file and "source_hash" not in wrap_file:
            raise SourceError("Wrap file has source_url without hash")
        if "patch_url" in wrap_file and "patch_hash":
            raise SourceError("Wrap file has patch_url without hash")

        return {
            "directory": wrap_file.get("directory", self.wrap_name),
            "wrap-hash": util.sha256sum(full_path)
        }

    def _wrap_directory(self):
        return os.path.join(
            self.get_mirror_directory(), self.wrap_hash
        )

    def fetch(self, previous_sources_dir):
        self.call(
            [self.meson, "subprojects", "download", self.wrap_name, "--sourcedir", previous_sources_dir],
            fail=True,
        )
        os.rename(
            os.path.join(previous_sources_dir, "subprojects", self.directory),
            self._wrap_directory(),
        )

    def stage(self, directory):
        shutil.copytree(self._wrap_directory(), os.path.join(directory, "subprojects", self.directory))

    def is_cached(self):
        os.path.exists(self._wrap_directory())


def setup():
    return MesonWrapFile
