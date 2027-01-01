{
  lib,
  stdenv,
  runCommand,
  bitwig-studio6,
}:
# Bitwig has no headless entry point, so the check reads the dynamic linker's
# view instead of starting the program. autoPatchelf fails the build for an
# unresolved needed library, but not for a library that a binary loads by name
# at run time; ldd lists those as "not found" in the installed files.
runCommand "bitwig-studio6-libraries"
  {
    strictDeps = true;
    nativeBuildInputs = [ stdenv.cc.libc.bin ];
  }
  ''
    set -euo pipefail

    programs=(
      ${lib.getExe bitwig-studio6}
      ${bitwig-studio6}/libexec/bitwig-studio
    )
    # Only the shared objects and the programs of the JRE: its configuration and
    # legal files are not ELF, and ldd would only complain about them.
    missing=$(
      {
        printf '%s\n' "''${programs[@]}"
        find ${bitwig-studio6}/libexec/lib/jre -type f \( -name '*.so' -o -path '*/bin/*' \)
      } | xargs -r ldd 2>&1 | grep 'not found' || true
    )
    if [ -n "$missing" ]; then
      printf '%s\n' "$missing" >&2
      exit 1
    fi

    touch $out
  ''
