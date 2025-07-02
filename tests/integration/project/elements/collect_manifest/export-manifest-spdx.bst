kind: collect_manifest

build-depends:
- collect_manifest/deps.bst

config:
  path: export-manifest-spdx.json
  use-source-provenance: false
  output-type: "spdx"
