{
  lib,
  runCommand,
  python,
  muscriptor,
}:
let
  # The script imports muscriptor from its site-packages next to the
  # dependency environment; withPackages cannot take the application itself.
  pythonWithDependencies = python.withPackages (_: muscriptor.dependencies);
in
runCommand "muscriptor-serve-check"
  {
    strictDeps = true;
    nativeBuildInputs = [
      pythonWithDependencies
      muscriptor
    ];
  }
  ''
    export PYTHONPATH=${muscriptor}/${python.sitePackages}
    ${lib.getExe' pythonWithDependencies "python3"} ${./serve-check.py} ${lib.getExe muscriptor} "$TMPDIR/serve"
    touch $out
  ''
