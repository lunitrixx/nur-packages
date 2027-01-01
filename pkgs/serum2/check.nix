{
  lib,
  runCommand,
  stdenv,
  serum2,
}:
# A library that does not resolve only shows up when a host loads the plugin, so
# the check runs ldd on the module and fails on any unresolved dependency.
runCommand "serum2-ldd"
  {
    nativeBuildInputs = [ (lib.getBin stdenv.cc.libc) ];
  }
  ''
    bundle=${serum2}/lib/vst3/Serum2.vst3
    test -f "$bundle/Contents/Resources/moduleinfo.json"
    if ldd "$bundle/Contents/x86_64-linux/Serum2.so" | grep -F "not found"; then
      echo "Serum2.so has unresolved libraries" >&2
      exit 1
    fi
    touch $out
  ''
