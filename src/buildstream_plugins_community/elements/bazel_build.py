#
#  Copyright (C) 2016, 2019 Codethink Limited
#  Copyright (C) 2018 Bloomberg Finance LP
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
#        Thomas Coldrick <thomas.coldrick@codethink.co.uk>
"""
BuildElement implementation for Bazel builds. This plugin should be
sufficiently powerful to build any Bazel project, provided it is
combined with sources to fetch any external Bazel dependencies.

This plugin really just provides a nice way to run Bazel, with overwriteable
variables you can use to add options. Some sensible looking defaults have
been set, which can be overridden using specific variables.

Most importantly, you should specify the *target* variable with the Bazel
target you wish to build, e.g. ``//foo:bar``.

.. literalinclude:: ../../../src/buildstream_plugins_community/elements/bazel_build.yaml
     :language: yaml
"""

from buildstream import BuildElement


class BazelElement(BuildElement):

    BST_MIN_VERSION = "2.0"

    def configure_sandbox(self, sandbox):
        super().configure_sandbox(sandbox)

        # We set this to be the output user root for bazel. Perhaps we
        # could just use a tmpdir, but I think this could mean we lose
        # the output between build and install. We also may want this to
        # persist for the cache.
        #
        sandbox.mark_directory("/bazel-home")


def setup():
    return BazelElement
