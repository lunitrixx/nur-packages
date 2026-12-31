{
  lib,
  runCommand,
  glibc,
  audiogridder,
}:
# The plugins are loaded by hosts and the server is started by the plugin, so a missing library is the failure a
# user would hit. The server has no version flag, so it is only linked here, not run; the run is covered by the
# end-to-end check.
runCommand "audiogridder-smoke"
  {
    preferLocalBuild = true;
    nativeBuildInputs = [ glibc.bin ];
    strictDeps = true;
  }
  ''
    mkdir -p $out
    : > $out/ldd.log
    for object in ${audiogridder}/lib/vst3/*.vst3/Contents/x86_64-linux/*.so \
      ${audiogridder}/lib/lv2/*.lv2/*.so \
      ${audiogridder}/lib/clap/*.clap \
      ${lib.getExe audiogridder}; do
      ldd "$object" >> $out/ldd.log
    done
    if grep -q "not found" $out/ldd.log; then
      grep "not found" $out/ldd.log >&2
      exit 1
    fi
    test "$(grep -c "=>" $out/ldd.log)" -gt 0
    echo "smoke-audiogridder: every plugin library and the server resolve their dependencies"
  ''
