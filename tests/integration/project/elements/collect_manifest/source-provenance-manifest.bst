kind: collect_manifest

build-depends:
- collect_manifest/deps.bst

config:
  path: source-provenance-manifest.json
  use-source-provenance: true
  output-type: "manifest"
