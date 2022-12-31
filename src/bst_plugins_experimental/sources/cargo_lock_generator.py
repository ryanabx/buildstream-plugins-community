#
#  Copyright (C) 2023 Seppo Yli-Olli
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
#         Seppo Yli-Olli <seppo.yli-olli@gmail.com>

import os
import shutil

from buildstream import Source, utils, SourceError


class CargoLockGeneratorSource(Source):
    BST_MIN_VERSION = "2.0"
    BST_REQUIRES_PREVIOUS_SOURCES_TRACK = True

    def configure(self, node):
        node.validate_keys(Source.COMMON_CONFIG_KEYS + ["path"])
        self.path = node.get_str("path", None)

    def preflight(self):
        self.host_cargo = utils.get_host_tool("cargo")

    def get_unique_key(self):
        return ["path"]

    def is_resolved(self):
        return True

    def is_cached(self):
        return True

    def load_ref(self, node):
        pass

    def get_ref(self):
        return None

    def set_ref(self, ref, node):
        pass

    def fetch(self):
        pass

    @property
    def _lock_file(self):
        return os.path.join(self.get_mirror_directory(), "Cargo.lock")

    def stage(self, directory: str):
        if os.path.exists(self._lock_file):
            target = os.path.join(directory, "Cargo.lock")
            os.copyfile(self._lock_file, target)

    def track(self, previous_sources_dir: str):
        if not self.path:
            full_path = previous_sources_dir
        else:
            full_path = os.path.join(previous_sources_dir, self.path)

        source = os.path.join(full_path, "Cargo.lock")
        if os.path.exists(source):
            return

        target = self._lock_file
        with self.timed_activity(f"Generating {target}"):
            self.call(
                [self.host_cargo, "generate-lockfile"],
                cwd=full_path,
            )
        shutil.copyfile(source, target)

def setup():
    return CargoLockGeneratorSource
