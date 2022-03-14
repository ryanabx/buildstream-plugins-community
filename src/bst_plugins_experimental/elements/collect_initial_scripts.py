#
#  Copyright (C) 2019 Codethink Limited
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

import os
import re
from buildstream import Element


class ExtractInitialScriptsElement(Element):

    BST_MIN_VERSION = "2.0"
    BST_FORBID_RDEPENDS = True
    BST_FORBID_SOURCES = True

    def configure(self, node):
        node.validate_keys(["path"])

        self.path = node.get_str("path")

    def preflight(self):
        pass

    def get_unique_key(self):
        key = {
            "path": self.path,
        }
        return key

    def configure_sandbox(self, sandbox):
        pass

    def stage(self, sandbox):
        pass

    def assemble(self, sandbox):
        basedir = sandbox.get_virtual_directory()
        path_components = self.path.strip(os.sep).split(os.sep)

        index = 0
        for dependency in self.dependencies():
            public = dependency.get_public_data("initial-script")
            if public and "script" in public:
                script = self.node_subst_vars(public.get_scalar("script"))
                index += 1
                depname = re.sub("[^A-Za-z0-9]", "_", dependency.name)
                basename = "{:03}-{}".format(index, depname)

                pathdir = basedir.descend(*path_components, create=True)
                with pathdir.open_file(basename, mode="w") as f:
                    f.write(script)
                    os.chmod(f.fileno(), 0o755)

        return os.sep


def setup():
    return ExtractInitialScriptsElement
