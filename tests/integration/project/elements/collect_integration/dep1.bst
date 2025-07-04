kind: import


variables:
  test-variable: 1

public:
  bst:
    integration-commands:
    - foo %{test-variable}
    - bar

sources:
- kind: local
  path: files/patches/test
