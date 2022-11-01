# Copyright (c) 2022 Abderrahim Kitouni
#
#
#  This program is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation; either
#  version 2 of the License, or (at your option) any later version.
#
#  This library is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
#  Lesser General Public License for more details.
#
#  You should have received a copy of the GNU Lesser General Public
#  License along with this library. If not, see <http://www.gnu.org/licenses/>.

#
# Authors:
#        Abderrahim Kitouni <akitouni@gnome.org
#        Seppo Yli-Olli <seppo.yliolli@gmail.com>


"""
git-tag - extension of BuildStream git plugin to track latest tag
=================================================================

**Host dependencies**

  * git

**Usage:**

.. code:: yaml

   # Specify the git_tag source kind
   kind: git_tag

   # Optionally specify a relative staging directory
   # directory: path/to/stage

   # Specify the repository url, using an alias defined
   # in your project configuration is recommended
   url: upstream:foo.git

   # Optionally specify a symbolic tracking branch or tag, this
   # will be used to update the 'ref' when refreshing the pipeline.
   # When not starting with refs/, track will match both heads and tags
   track:
   - master

   # Optionally exclude a list of glob patterns from tracked tags
   # NOTE: This does nothing tracking is not enabled
   exclude:

   # Specify the commit ref, this must be specified in order to
   # checkout sources and build, but can be automatically updated
   # if the 'track' attribute was specified.
   ref: d63cbb6fdc0bbdadc4a1b92284826a6d63a7ebcd

   # Fetch a full clone instead of a shallow clone.
   full-clone: False

**Configurable Warnings:**
"""

import re
import fnmatch

from dulwich.client import get_transport_and_path

from ._git_base import BaseGit


SPLITTER_REGEX = re.compile(r"[a-zA-Z]+|[0-9]+")


def version_sort_key(elt):
    return [
        # to sort letters before digits
        (-1, part) if part.isalpha() else (int(part), "")
        for part in SPLITTER_REGEX.findall(elt)
    ]


def build_pattern_list(node, key):
    patterns = []
    for pattern in node.get_str_list(key, []):
        if pattern.startswith("refs/"):
            patterns.append(pattern)
        else:
            patterns.append(f"refs/heads/{pattern}")
            patterns.append(f"refs/tags/{pattern}")
    return patterns


class GitSource(BaseGit):
    BST_MIN_VERSION = "2.0"
    EXTRA_CONFIG_KEYS = ["track", "exclude"]

    def configure(self, node):
        super().configure(node)

        self.tracking = build_pattern_list(node, "track")
        self.exclude = build_pattern_list(node, "exclude")

    def _should_match(self, ref):
        for pattern in self.tracking:
            if fnmatch.fnmatch(ref, pattern) and not self._should_exclude(ref):
                return True
        return False

    def _should_exclude(self, ref):
        for pattern in self.exclude:
            if fnmatch.fnmatch(ref, pattern):
                return True
        return False

    def track(self):
        if not self.tracking:
            return None

        client, path = get_transport_and_path(self.url)
        refs_dict = client.get_refs(path)
        all_refs = {r.decode() for r in refs_dict}

        matching_refs = set()

        for ref in all_refs:
            if ref.endswith("^"):
                raise Exception(ref)
            if self._should_match(ref):
                matching_refs.add(ref)

        ref = max(matching_refs, key=version_sort_key)

        resolved = refs_dict[ref.encode()].decode()
        if "tags" in ref:
            tag = ref.split("/", 2)[-1]
            if tag.endswith("^{}"):
                tag = tag[:-3]
            return f"{tag}-0-g{resolved}"
        else:
            return resolved


def setup():
    return GitSource
