# Ignore failures, see https://github.com/SWE-agent/SWE-agent/issues/1179
#
# These dependencies are only needed for optional filemap rendering in the editor.
# Installing them inside every per-instance container can be slow/unreliable (PyPI access),
# and has been observed to hit the tool install timeout. By default we skip this step.
#
# If you want to enable it, set: SWE_AGENT_INSTALL_TREE_SITTER=1
if [ "${SWE_AGENT_INSTALL_TREE_SITTER:-0}" = "1" ]; then
  pip install --disable-pip-version-check --no-input 'tree-sitter==0.21.3' || true
  pip install --disable-pip-version-check --no-input 'tree-sitter-languages' || true
fi