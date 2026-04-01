#
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.

#
# This plugin is based on the autotools plugin from https://github.com/apache/buildstream-plugins/
# repository and was copied from 432a00368261e01c2827071d67c477bfe4a55664 (2.7.0)
#


"""
autotools_recc - Autotools build element using RECC for compilation
===================================================================
This is a :mod:`BuildElement <buildstream.buildelement>` implementation for
using Autotools build scripts (also known as the `GNU Build System
<https://en.wikipedia.org/wiki/GNU_Build_System>`_) and
`RECC <https://buildgrid.gitlab.io/buildbox/buildbox/recc>`_ compiler launcher.

This plugin is based on the `autotools <https://apache.github.io/buildstream-plugins/elements/autotools.html>`_
plugin, and retains all the configuration options defined therein.

To use this plugin, you need to set the ``RECC_REMOTE_PLATFORM_chrootRootDigest``
environment variable (which RECC translates to the ``chrootRootDigest``
platform property) by using the
`digest-environment dependency configuration <https://docs.buildstream.build/2.6/buildstream.buildelement.html#digest-environment-for-dependencies>`_.
Further configuration can be made using the
`RECC environment variables <https://buildgrid.gitlab.io/buildbox/buildbox/recc-configuration-variables.html>`_.

.. code:: yaml

   kind: autotools_recc

   build-depends:
   # ...
   - filename: components/gcc.bst
     config:
       digest-environment: RECC_REMOTE_PLATFORM_chrootRootDigest

See `built-in functionality documentation
<https://docs.buildstream.build/master/buildstream.buildelement.html#core-buildelement-builtins>`_ for
details on common configuration options for build elements.
"""

from buildstream import BuildElement


class AutotoolsRECCElement(BuildElement):

    BST_MIN_VERSION = "2.6"


def setup():
    return AutotoolsRECCElement
