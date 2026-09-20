# Synthetic Abendblatt named-algorithm pilot

This original synthetic fixture exercises the only issue #41 exceptional
algorithm: `abendblatt.deobfuscate`. The name is explicitly present in YAML; no
hostname dispatch or site implementation registry selects it.

The decoder writes a DOM text node, so decoded hostile characters cannot become
markup. This fixture is not a captured publisher page and does not establish
current-site compatibility.
