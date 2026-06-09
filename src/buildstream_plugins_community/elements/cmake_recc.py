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
# This plugin is based on the cmake plugin from https://github.com/apache/buildstream-plugins/
# repository and was copied from 432a00368261e01c2827071d67c477bfe4a55664 (2.7.0)
#

"""
cmake_recc - CMake build element using RECC for compilation
===========================================================
This is a `BuildElement
<https://docs.buildstream.build/master/buildstream.buildelement.html#module-buildstream.buildelement>`_
implementation for using the `CMake <https://cmake.org/>`_ build system and
`RECC <https://buildgrid.gitlab.io/buildbox/buildbox/recc>`_ compiler launcher.

This plugin is based on the `cmake <https://apache.github.io/buildstream-plugins/elements/cmake.html>`_
plugin, and retains all the configuration options defined therein.

To use this plugin, you need to set the ``RECC_REMOTE_PLATFORM_chrootRootDigest``
environment variable (which RECC translates to the ``chrootRootDigest``
platform property) by using the
`digest-environment dependency configuration <https://docs.buildstream.build/2.6/buildstream.buildelement.html#digest-environment-for-dependencies>`_.
Further configuration can be made using the
`RECC environment variables <https://buildgrid.gitlab.io/buildbox/buildbox/recc-configuration-variables.html>`_.

.. code:: yaml

   kind: cmake_recc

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


class CMakeRECCElement(BuildElement):

    BST_MIN_VERSION = "2.6"


def setup():
    return CMakeRECCElement
