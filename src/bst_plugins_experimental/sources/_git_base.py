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


from dataclasses import dataclass
import os
import re
import stat

from buildstream import Source, SourceError
from buildstream import utils

from dulwich.repo import Repo
from dulwich.client import get_transport_and_path
from dulwich.errors import GitProtocolError


REF_REGEX = re.compile(r"(?:(.*)(?:-(\d+)-g))?([0-9a-f]{40})")


@dataclass
class RepoInfo:
    primary: bool
    ref: str
    url: str


class BaseGit(Source):
    BST_MIN_VERSION = "2.0"

    EXTRA_CONFIG_KEYS = []

    def configure(self, node):
        CONFIG_KEYS = ["ref", "url", "directory", "full_clone"]

        node.validate_keys(
            Source.COMMON_CONFIG_KEYS + CONFIG_KEYS + self.EXTRA_CONFIG_KEYS
        )
        self.ref = None
        self.load_ref(node)

        self.original_url = node.get_str("url")
        self.directory = node.get_str("directory", ".")
        self.full_clone = node.get_bool("full_clone", False)

        self.url = self.translate_url(self.original_url)
        self.mirror_dir = os.path.join(
            self.get_mirror_directory(),
            utils.url_directory_name(self.original_url.removesuffix(".git"))
            + ".git",
        )

        # make the url-manifest script happy
        self.mirror = RepoInfo(
            primary=True, ref=self.ref, url=self.original_url
        )

    def _open_repo(self):
        try:
            return Repo.init_bare(self.mirror_dir, mkdir=True)
        except FileExistsError:
            return Repo(self.mirror_dir, bare=True)

    def preflight(self):
        pass

    def get_unique_key(self):
        return {"ref": self.ref}

    # loading and saving refs
    def load_ref(self, node):
        if "ref" in node:
            ref = node.get_str("ref")
            if REF_REGEX.match(ref) is None:
                raise SourceError(
                    "ref {} is not in the expected format".format(ref)
                )
            self.ref = ref

    def get_ref(self):
        return self.ref

    def set_ref(self, ref, node):
        self.ref = ref
        node["ref"] = ref

    def is_cached(self):
        tag, _, sha = REF_REGEX.match(self.ref).groups()

        repo = self._open_repo()

        cached = sha.encode() in repo
        if tag:
            ref = b"refs/tags/" + tag.encode()
            cached_ref = ref in repo

            cached = cached and cached_ref

        return cached

    def track(self):
        pass

    def fetch(self):
        tag, _, sha = REF_REGEX.match(self.ref).groups()

        def wants(refs):
            wanted = set()
            if tag:
                refname = f"refs/tags/{tag}".encode()
                if refname in refs:
                    wanted.add(refs[refname])
                else:
                    raise SourceError(
                        f"ref {refname} not found in remote {self.url}"
                    )

            if sha.encode() in refs.values() and not self.full_clone:
                wanted.add(sha.encode())
            else:
                # we want everything
                wanted.update(refs.values())
            return wanted

        repo = self._open_repo()

        with self.timed_activity("Fetching from {}".format(self.url)):
            client, path = get_transport_and_path(self.url)

            try:
                remote_refs = client.fetch(path, repo, determine_wants=wants)
            except GitProtocolError as e:
                raise SourceError(f"failed to fetch: {e}") from e
            # should be more specific
            except Exception as e:
                raise SourceError(f"failed to fetch: {e}") from e

            for ref, sha in remote_refs.items():
                if ref.endswith(b"^{}"):
                    continue
                if sha in repo:
                    repo[ref] = sha

        if not self.is_cached():
            raise SourceError(f"{sha} not found in remote {self.url}")

    def find_trees(self, repo, root_sha, trees):
        trees.append(root_sha)

        for _, mode, sha in repo[root_sha].items():
            if stat.S_ISDIR(mode):
                self.find_trees(repo, sha, trees)

    def stage(self, directory):
        source = self._open_repo()
        dest = Repo.init(directory)
        tag, _, sha = REF_REGEX.match(self.ref).groups()
        commit = source[sha.encode()]
        if commit.type_name == b"tag":
            self.warn("{commit.id} points to a tag, not to a commit")
            commit = source[commit.object[1]]

        self.status(f"checking out {commit.id}")

        objects = {}

        if tag:
            tag_obj = source[b"refs/tags/" + tag.encode()]
            dest[b"refs/tags/" + tag.encode()] = tag_obj.id

            if tag_obj.type_name == b"tag":
                objects[tag_obj.id] = tag_obj
                base = source[tag_obj.object[1]]
            else:
                base = tag_obj
        else:
            base = commit

        # I've seen this once at least: a tag that points to a tag, but we don't go recursing
        if base.type_name == b"tag":
            base = source[base.object[1]]

        if base.type_name != b"commit":
            raise SourceError(
                "tag {} does not point to a commit (type {})".format(
                    tag, tag_obj.type_name.decode()
                )
            )

        self.status(
            "commit {} base {} base parents {}".format(
                commit.id, base.id, base.parents
            )
        )

        if base == commit:
            objects[commit.id] = commit
        else:
            for entry in source.get_walker(commit.id, base.parents):
                objects[entry.commit.id] = entry.commit

        shallow = [base.id]
        trees = []

        for obj in objects.values():
            if obj.type_name != b"commit":
                continue

            if not all(p in objects for p in obj.parents):
                shallow.append(obj.id)

            # `git log .` and `git describe --dirty` need the tree objects
            self.find_trees(source, obj.tree, trees)

        for tree in trees:
            objects[tree] = source[tree]

        self.status(f"Adding {len(objects)} objects")
        dest.update_shallow(shallow, [])
        for obj in objects.values():
            dest.object_store.add_object(obj)

        dest.refs[b"HEAD"] = commit.id

        # checkout
        with self.timed_activity(
            "Checking out {} from git".format(commit.id.decode())
        ):
            dest = Repo(directory, object_store=source.object_store)
            dest.reset_index(commit.tree)
