kind: collect_manifest

build-depends:
- collect_manifest/deps.bst

config:
  path: source-provenance-spdx.json
  use-source-provenance: true
  output-type: "spdx"
