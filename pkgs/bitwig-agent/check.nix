{
  runCommand,
  unzip,
  bitwig-agent,
  expectedExtensionHash,
  version,
}:
let
  # The manifest of the release publishes SHA-256 in hex; sha256sum prints hex.
  expectedHex = builtins.convertHash {
    hash = expectedExtensionHash;
    toHashFormat = "base16";
  };
in
runCommand "bitwig-agent-smoke"
  {
    nativeBuildInputs = [ unzip ];
  }
  ''
    set -euo pipefail

    # Offline entrypoints: parsing --help and --mcp-config starts nothing.
    ${bitwig-agent}/bin/bitwig-agent --help > /dev/null
    ${bitwig-agent}/bin/bitwig-agent-mcp --help > /dev/null
    ${bitwig-agent}/bin/bitwig-agent-install --version | grep -F "${version}"

    # The default endpoint of the extension; the MCP configuration must use it.
    ${bitwig-agent}/bin/bitwig-agent-install --mcp-config > mcp-config.json
    grep -F '"BITWIG_AGENT_PORT": "61172"' mcp-config.json

    # The installer copies the bundled extension into a scratch directory; the
    # copy must be byte-identical to the file in the package.
    extension=${bitwig-agent}/share/bitwig-agent/BitwigAgent.bwextension
    ${bitwig-agent}/bin/bitwig-agent-install --extension "$extension" --destination "$TMPDIR/Extensions"
    cmp "$extension" "$TMPDIR/Extensions/BitwigAgent.bwextension"

    echo "${expectedHex}  $extension" | sha256sum --check --status
    # The upstream build writes lower-case keys (scripts/build.py), and Java property keys are case-sensitive.
    unzip -p "$extension" bitwig-agent-build.properties | tr -d '\r' | grep -Fx "version=${version}"

    touch $out
  ''
