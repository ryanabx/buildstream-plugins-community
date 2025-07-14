
"""Flatpak Element

A buildstream plugin used to create a flatpak from its build-dependencies,
using the same configuration as flatpak-builder.

It uses flatpak and expects to have it as an environment dependency.
"""

import os
from buildstream import utils
from buildstream import Element, ElementError
#from buildstream.sandbox import SandboxFlags
import configparser

def to_bool(s):
    if s in ('true', 'True'):
        return True
    if s in ('false', 'False'):
        return False
    raise TypeError('Cannot convert string "{}" to boolean'.format(s))

class FlatpakElement(Element):
    BST_MIN_VERSION = "2.0"
    BST_ARTIFACT_VERSION = 0.11

    BST_STRICT_REBUILD = True
    BST_FORBID_RDEPENDS = True
    BST_FORBID_SOURCES = True

    _SUPPORTED = [
        'modules',
        'build-runtime',
        'build-extension',
        'runtime',
        'runtime-version',
        'sdk',
        'id', 'app-id',
        'finish-args',
    ]
    _UNIMPLEMENTED = [
        'branch', 'default-branch',
        'collection-id', 'extension-tag',
        'command',
        'separate-locales', 'id-platform', 
        'sdk-extensions', 'platform-extensions',
        'extension-tag', 'tags',
        'metadata', 'metadata-platform', 'appstream-compose', 'inherit-extensions',
        'inherit-sdk-extensions',
        'rename-desktop-file', 'rename-appdata-file', 'rename-icon', 'appdata-license',
        'copy-icon', 'desktop-file-name-prefix', 'desktop-file-name-suffix'
    ]
    _UNSUPPORTED = [
        'var', 'writable-sdk', 'base', 'base-version', 'base-extensions', 'build-options',
        'cleanup', 'cleanup-commands', 'cleanup-platform', 'cleanup-platform-commands',
        'prepare-platform-commands'
    ]

    def configure(self, node):
        node.validate_keys(self._SUPPORTED + self._UNIMPLEMENTED + self._UNSUPPORTED)
        node.validate_keys(self._SUPPORTED)
        #self.modules = node.get_str_list('modules')

        self.name = node.get_str('id', None) or node.get_str('app-id', None)
        if not self.name:
            raise ElementError("Missing id")

        self.runtime = node.get_str('runtime')
        self.sdk = node.get_str('sdk')
        self.runtime_version = node.get_str("runtime-version")

        self.arch = "x86_64"

        self.build_runtime = node.get_bool('build-runtime', False)
        self.build_extension = node.get_bool('build-extension', False)

        finish_config = node.get_str_list('finish-args')
        #finish_var = self.get_variable('finish-args')
        #if finish_config:
        self.finish_args = ' '.join(finish_config)
        #else:
        #    self._finish_args = finish_var

    def preflight(self):
        pass

    def get_unique_key(self):
        key = {
            "name": self.name,
            "runtime": self.runtime,
            "arch": self.arch,
            "runtime-version": self.runtime_version,
            "sdk": self.sdk,
            "build-runtime": self.build_runtime,
            "finish-args": self.finish_args,
        }

        return key

    def configure_dependencies(self, dependencies):
        self.modules = []
        self.non_modules = []
        for dep in dependencies:
            module = False
            if dep.config:
                module = dep.config.get_bool("module", False)

            if module:
                self.modules.append(dep.element)
            else:
                self.non_modules.append(dep.element)

    def configure_sandbox(self, sandbox):
        sandbox.set_environment(self.get_environment())

        build_root = self.get_variable('build-root')
        install_root = self.get_variable('install-root')

        #sandbox.mark_directory('/')
        sandbox.mark_directory(install_root)
        sandbox.mark_directory(build_root)

        #sandbox.set_work_directory(build_root)

    def stage(self, sandbox):
        build_root = self.get_variable('build-root')

        with self.timed_activity("Staging dependencies at: /", silent_nested=True):
            self.stage_dependency_artifacts(sandbox, self.non_modules)

        with self.timed_activity("Staging dependencies at: {}".format(build_root), silent_nested=True):
            self.stage_dependency_artifacts(sandbox, self.modules, path=build_root)

        if self.non_modules:
            with self.timed_activity("Integrating sandbox", silent_nested=True), sandbox.batch():
                for dep in self.dependencies(self.non_modules):
                    dep.integrate(sandbox)

    def assemble(self, sandbox):
        build_root = self.get_variable('build-root')
        install_root = self.get_variable('install-root')

        realpath = lambda path: os.path.join(sandbox.get_directory(),
                                             os.path.relpath(path, '/'))

        root_vdir = sandbox.get_virtual_directory()

        build_vdir = root_vdir.open_directory(build_root.lstrip("/"))

        # `flatpak build-init` without the need to have the runtime installed
        with build_vdir.open_file("metadata", mode="w") as f:
            f.write("\n".join([
                '[Application]',
                'name={}'.format(self.name),
                'runtime={}/{}/{}'.format(self.runtime, self.arch, self.runtime_version),
                'sdk={}'.format(self.sdk, self.arch, self.runtime_version),
                ]))

        # builddir = realpath(flatpakdir)

        # if self._build_runtime:
        #     filesdir = os.path.join(builddir, 'usr')
        #     etcdir = os.path.join(filesdir, 'etc')
        # else:
        #     filesdir = os.path.join(builddir, 'files')

        #raise ElementError("test")

        with self.timed_activity('Adding modules {}'.format(self.build_runtime)):
            if self.build_runtime:
                usr_etc = build_vdir.open_directory("usr/etc", create=True)
                usr_etc.import_files(build_vdir.open_directory("etc"))
            else:
                files = build_vdir.open_directory("files", create=True)
                files.import_files(build_vdir.open_directory("app"))

        with self.timed_activity('Cleaning up'):
            pass

        with self.timed_activity('Finishing'):
            cmd = 'flatpak build-finish {} {}'.format(build_root, self.finish_args)

            self.status('Running command', detail=cmd)
            exitcode = sandbox.run(['sh', '-c', '-e', cmd + '\n'])

            if exitcode != 0:
                raise ElementError('Finishing failed with exit code {}'.format(exitcode))

        with self.timed_activity("Exporting"):
            cmd = 'flatpak build-export --disable-sandbox {} {}'.format(install_root, build_root)

            self.status('Running command', detail=cmd)
            exitcode = sandbox.run(['sh', '-c', '-e', cmd + '\n'])

            if exitcode != 0:
                raise ElementError('Finishing failed with exit code {}'.format(exitcode))

        return install_root.lstrip("/")

        assert False
        
def setup():
    return FlatpakElement
