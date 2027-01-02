{
  lib,
  runCommand,
  python,
  muscriptor,
  tinyModel,
}:
runCommand "muscriptor-serve-check"
  {
    strictDeps = true;
    nativeBuildInputs = [ muscriptor ];
  }
  ''
    ${lib.getExe' python "python3"} ${./serve-check.py} ${lib.getExe muscriptor} ${tinyModel}/tiny.safetensors "$TMPDIR/serve"
    touch $out
  ''
