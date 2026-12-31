{
  lib,
  runCommand,
  glibc,
  toneboosters-archive,
}:
# Plugins have no headless entry point, so the check is that every shipped
# library (VST2 .so and the VST3 bundles' .so) resolves its dependencies: the
# failure a host would hit when loading the plugin.
runCommand "toneboosters-archive-smoke"
  {
    preferLocalBuild = true;
    strictDeps = true;
    nativeBuildInputs = [ glibc.bin ];
  }
  ''
    mkdir -p $out
    : > $out/ldd.log
    for lib in ${toneboosters-archive}/lib/vst/*.so \
      ${toneboosters-archive}/lib/vst3/*.vst3/Contents/x86_64-linux/*.so; do
      ${lib.getExe' glibc.bin "ldd"} "$lib" >> $out/ldd.log
    done
    if grep -q "not found" $out/ldd.log; then
      grep "not found" $out/ldd.log >&2
      exit 1
    fi
    test "$(grep -c "=>" $out/ldd.log)" -gt 0
    echo "toneboosters-archive-smoke: every plugin library resolves its dependencies"
  ''
