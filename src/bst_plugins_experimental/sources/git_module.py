"""
git_module - plugin for handling git submodules
===========================================================s

**Usage:**

.. code:: yaml

   # Specify the git_module source kind
   kind: git_module

   # Specify the repository url, using an alias defined
   # in your project configuration is recommended.
   url: upstream:repo.git

   # Set the git submodule path
   path: path/to/directory
"""

import os

from buildstream import Source, SourceError
from dulwich import porcelain

from ._git_utils import GitMirror


class GitModuleSource(Source):
    BST_MIN_VERSION = "2.0"

    BST_REQUIRES_PREVIOUS_SOURCES_TRACK = True
    BST_REQUIRES_PREVIOUS_SOURCES_STAGE = True

    def configure(self, node):
        CONFIG_KEYS = ["ref", "url", "path"]

        node.validate_keys(Source.COMMON_CONFIG_KEYS + CONFIG_KEYS)
        self.ref = None
        self.load_ref(node)

        self.url = node.get_str("url")
        self.path = node.get_str("path")
        self.mark_download_url(self.url)

    def preflight(self):
        pass

    def get_unique_key(self):
        return {"ref": self.ref, "path": self.path, "bugfix": 0}

    # loading and saving refs
    def load_ref(self, node):
        if "ref" not in node:
            return
        self.ref = node.get_str("ref")

    def get_ref(self):
        return self.ref

    def set_ref(self, ref, node):
        self.ref = ref
        node["ref"] = ref

    def is_cached(self):
        mirror = GitMirror(
            self,
            self.url,
            self.ref,
        )
        return mirror.has_ref()

    def track(self, previous_sources_dir):
        for path, commit in porcelain.submodule_list(previous_sources_dir):
            if path == self.path:
                return commit
        raise SourceError(f"{self.path} is not a valid git submodule")

    def get_source_fetchers(self):
        yield GitMirror(
            self,
            self.url,
            self.ref,
        )

    def stage(self, directory):
        submodule_directory = os.path.join(directory, self.path)
        os.makedirs(submodule_directory, exist_ok=True)
        mirror = GitMirror(
            self,
            self.url,
            self.ref,
        )
        mirror.stage(directory)

    def init_workspace(self, directory):
        submodule_directory = os.path.join(directory, self.path)
        os.makedirs(submodule_directory, exist_ok=True)
        mirror = GitMirror(
            self,
            self.url,
            self.ref,
        )
        mirror.init_workspace(directory)


def setup():
    return GitModuleSource
